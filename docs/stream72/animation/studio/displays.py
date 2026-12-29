import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import skia as sk

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from plate import Book, ease, step
from timing import FPS, SCREENS, TAKES

WHITE = (222,235,241)
DIM = (107,138,155)
TEAL = (92,216,211)
GOLD = (255,195,100)


def color(rgb):
    return sk.ColorSetRGB(*rgb)


def brush(rgb, width=None):
    p=sk.Paint(Color=color(rgb),AntiAlias=True)
    if width is not None:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(width)
    return p


class Display:
    def __init__(self, data, fonts):
        self.book = Book(fonts)
        report = json.loads((data/"recognition.json").read_bytes())
        row = report["runs"]["one"]
        self.chain=report["runs"]["all"]
        self.labels=[name.strip("_") for name in report["classes"]]
        self.scores=np.asarray(row["softmax"])
        self.top=int(np.argmax(self.scores))
        if self.labels[self.top] != row["prediction"] or len(self.scores)!=12:
            raise ValueError("class order")
        with np.load(data/"recognition.npz",allow_pickle=False) as sample:
            self.a={k:sample[k] for k in sample.files}
        with np.load(data/"trace.npz",allow_pickle=False) as trace:
            self.a["y"]=trace["y"].astype("f4")/2048
            self.command=int(trace["launch"][0,2])
            self.first=int(trace["store"][0,2])
            self.address=int(trace["store"][0,1])
        product=self.a["gelu"][0].astype("f8")*self.a["fc2_kernel"][:,0]
        self.partial=self.a["fc2_bias"][0]+np.r_[0.,np.cumsum(product)]
        if abs(self.partial[-1]-self.a["fc2"][0,0])>2e-6:
            raise ValueError("Column 0 projection")
        self.pix=np.zeros((720,1280,4),dtype="u1")
        self.surface=sk.Surface.MakeRasterDirect(
            sk.ImageInfo.Make(1280,720,sk.ColorType.kRGBA_8888_ColorType,sk.AlphaType.kOpaque_AlphaType),
            self.pix,5120)
        self.g=self.surface.getCanvas()
        self.maps={}
        for name in ("features","x","y","gelu","fc2","hidden","cls"):
            v=self.a[name].copy()
            if name=="features":
                v=v.T[::-1]
                v=v-np.mean(v,axis=1,keepdims=True)
                v=v/np.maximum(np.std(v,axis=1,keepdims=True),1.e-6)
            q=np.sign(v)*np.sqrt(np.clip(np.abs(v)/np.max(np.abs(v)),0,1))
            cold=np.asarray([71,189,210])
            warm=np.asarray([255,188,96])
            image=np.zeros((*v.shape,4),dtype="u1")
            image[:,:,:3]=np.array([6,14,22])+np.abs(q)[:,:,None]*np.where((q>0)[:,:,None],warm,cold)*.94
            image[:,:,3]=255
            self.maps[name]=sk.Image.fromarray(image,colorType=sk.ColorType.kRGBA_8888_ColorType)

    def text(self,x,y,s,sz,clr=WHITE,face="m",right=False):
        w=self.book.width(s,face,sz)
        self.g.drawString(s,x-w if right else x,y+sz*.32,self.book.font(face,sz),brush(clr))

    def line(self,x,y,x1,y1,clr=DIM,lw=2):
        self.g.drawLine(x,y,x1,y1,brush(clr,lw))

    def rect(self,x,y,w,h,clr):
        if w>0 and h>0:
            self.g.drawRect(sk.Rect.MakeXYWH(float(x),float(y),float(w),float(h)),brush(clr))

    def heatmap(self,name,x,y,w,h,u=1.):
        self.g.save()
        self.g.clipRect(sk.Rect.MakeXYWH(x,y,w*u,h))
        self.g.drawImageRect(self.maps[name],sk.Rect.MakeXYWH(x,y,w,h))
        self.g.restore()
        if u<1.:
            self.line(x+w*u,y,x+w*u,y+h,WHITE,2)

    def layout(self,title,chapter):
        self.g.clear(color((2,6,10)))
        self.text(48,54,"KWT-1",44,WHITE,"mb")
        self.text(267,54,title,41,TEAL,"strong")
        self.text(1232,53,chapter,33,PALE_BLUE,"m",True)
        self.line(48,105,1232,105)

    def waveform(self,u,y,h):
        env=self.a["envelope"]
        for i,v in enumerate(env):
            x=58+i*1164/320
            extent=max(1.,float(v)*h)
            self.line(x,y-extent,x,y+extent,TEAL if i/320<=u else (25,57,68),2.8)

    def bench(self,t):
        self.layout("语音输入","SAMPLE  02")
        u=ease(step(t,.02,.95))
        for i in range(11):
            x=57+116.6*i
            self.line(x,152,x,559,(17,33,42))
        self.line(56,355,1222,355,DIM)
        self.waveform(u,355,198)
        self.line(57+1166*u,151,57+1166*u,567,GOLD,3)
        self.text(50,637,"16 kHz    /    16,000 samples",41)
        self.text(1230,635,f"{round(u*1000):04d} ms",43,GOLD,"mb",True)

    def features(self,t):
        self.layout("特征提取与编码","HOST   /   LAYER 02")
        self.waveform(1.,184,55)
        self.heatmap("features",54,288,555,260,ease(step(t,0,.50)))
        self.heatmap("x",689,288,535,260,ease(step(t,.40,.96)))
        self.text(54,598,"MFCC   98 × 40",41)
        self.text(689,598,"X   99 × 64",41,GOLD)
        self.text(633,406,"→",42,TEAL,"cn")
        self.text(54,671,"sw a0, 0(s2)",30,PALE_BLUE)
        self.text(689,671,f"a0  0x{self.command:08X}",30,PALE_BLUE)

    def tail(self,t):
        if t<.58:
            self.layout("从共享 SRAM 读回","HOST   /   LAYER 02")
            for i,(key,label) in enumerate((("y","FC1"),("gelu","GELU"),("fc2","FC2"),("hidden","ADD + LN"))):
                x=49+i*304
                self.heatmap(key,x,215,267,284,ease(step(t,i*.131,i*.131+.143)))
                self.text(x,166,label,38,TEAL if i<2 else GOLD,"mb")
                self.text(x,557,"99 × 256" if i<2 else "99 × 64",36)
            self.text(49,654,"40 / 2048 = 0.01953125",39,GOLD)
            self.text(1232,654,f"0x{self.first:08X}",37,PALE_BLUE,"m",True)
        else:
            self.layout("后续编码器","HOST   /   CLASS TOKEN")
            layer=min(11,3+int(step(t,.58,1)*9))
            for j in range(2,12):
                y=147+(j-2)*48
                self.text(54,y+15,f"{j:02d}",31,WHITE if j<=layer else DIM)
                if j<=layer:
                    self.g.save()
                    self.g.clipRect(sk.Rect.MakeXYWH(134,y,1076,33))
                    self.heatmap("cls",134,y-(j+1)*33,1076,13*33)
                    self.g.restore()
                else:
                    self.line(134,y+16,1210,y+16,(28,48,59))
            self.text(51,661,"更新分类向量",36,TEAL,"cn")
            self.text(1228,659,"CLS   1 × 64",41,GOLD,"m",True)

    def readout(self,t):
        self.layout("输出矩阵读回","SRAM   /   INT16")
        self.text(55,176,f"0x{self.address:08X}",43,PALE_BLUE)
        self.text(400,176,f"0x{self.first:08X}",48,WHITE,"mb")
        hi,lo=(self.first >> 16),self.first & 65535
        self.text(773,176,f"HI  {hi}",37,TEAL)
        self.text(1034,176,f"LO  {lo}",37,GOLD)
        self.line(55,232,1225,232)
        self.heatmap("y",55,290,490,249,ease(step(t,.02,.45)))
        self.heatmap("gelu",709,290,510,249,ease(step(t,.39,.83)))
        self.text(55,592,"FC1    /    99 × 256",37,TEAL)
        self.text(709,592,"GELU   /    99 × 256",37,GOLD)
        self.text(587,410,"→",62,WHITE,"cn")
        self.text(55,663,f"{lo} / 2048 = {self.a['y'][0,0]:.8f}",39)
        if t>=.42:
            self.text(709,663,f"g(z) = {self.a['gelu'][0,0]:.8f}",39)

    def fc2view(self,t):
        self.layout("第二线性层","HOST   /   FC2")
        n=round(256*ease(step(t,0,.72)))
        self.text(52,165,"FC2[0, 0]",40,TEAL,"mb")
        self.text(751,165,f"k = {n:3d} / 256",33,PALE_BLUE,"m",True)
        values=self.partial
        y=470.-230*(values-values.min())/np.ptp(values)
        for i in range(5):
            self.line(55,239+i*58,749,239+i*58,(23,44,54),1.6)
        for i in range(n):
            self.line(56+2.7*i,y[i],56+2.7*(i+1),y[i+1],TEAL,3.7)
        self.g.drawCircle(56+2.7*n,y[n],6.8,brush(GOLD))
        self.text(56,537,f"SUM    {values[n]:+.7f}",39,WHITE,"mb")
        self.heatmap("hidden",825,226,396,266,ease(step(t,.56,.91)))
        self.text(824,165,"ADD + LN",40,GOLD,"mb")
        self.text(825,537,"99 × 64",38)
        self.line(49,596,1232,596)
        if n==256:
            self.text(55,658,f"X  {self.a['x'][0,0]:.6f}",37,PALE_BLUE)
            self.text(456,658,f"ADD  {self.a['residual'][0,0]:.6f}",37,WHITE)
            self.text(1231,658,f"LN  {self.a['hidden'][0,0]:.6f}",37,GOLD,"mb",True)
        else:
            self.text(55,658,"256 项乘积逐项累加，初值为偏置",37,PALE_BLUE,"cn")

    def chainview(self,t):
        self.layout("逐层读回与分类","12 × FC1   /   RTL")
        items=self.chain["tasks"]
        n=min(12,int(12*step(t,.02,.77)))
        for j,r in enumerate(items):
            y=149+45*j
            self.text(55,y,f"{j:02d}",31,WHITE if j<n else DIM)
            self.rect(122,y-9,395,18,(23,41,55))
            if j<n:
                self.rect(122,y-9,395*r["cycles"]/50000,18,TEAL if j!=n-1 else GOLD)
                self.text(694,y,f"{r['cycles']:,}",33,WHITE,"m",True)
        self.line(752,140,752,674,DIM)
        self.text(807,178,"累计周期数",37,TEAL,"cn")
        self.text(801,269,f"{sum(r['cycles'] for r in items[:n]):,}",81,WHITE,"mb")
        self.text(805,374,"结果字数",37,TEAL,"cn")
        self.text(803,447,f"{sum(r['writes'] for r in items[:n]):,}",63,WHITE,"mb")
        if n==12:
            self.text(801,594,self.chain["prediction"].upper(),92,GOLD,"mb")
            self.text(1237,592,f"{max(self.chain['softmax']):.2%}",48,GOLD,"mb",True)

    def result(self,t):
        self.layout("关键词识别","HOST   /   SOFTMAX")
        self.text(60,231,"预测类别",40,TEAL,"strong")
        self.text(42,339,self.labels[self.top].upper(),166,WHITE,"mb")
        self.text(57,492,f"{self.scores[self.top]:.2%}",79,GOLD,"m")
        self.text(60,619,"12 类   /   样本 2",32,PALE_BLUE,"cn")
        self.line(496,146,496,674,DIM,2)
        for i,(label,value) in enumerate(zip(self.labels,self.scores,strict=True)):
            y=156+i*45
            clr=GOLD if i==self.top else WHITE
            self.text(531,y,label,32,clr,"m")
            self.rect(694,y-8,355,16,(23,41,55))
            self.rect(694,y-8,value*355,16,clr)
            self.text(1225,y,f"{value:.2%}",31,clr,"m",True)

    def save(self,name,t,path):
        getattr(self,name)(t)
        self.surface.flushAndSubmit()
        Image.fromarray(self.pix[:,:,:3]).save(path,compress_level=2)


PALE_BLUE=(157,185,205)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("data",type=Path)
    p.add_argument("fonts",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("--shots",nargs="+",choices=SCREENS,default=SCREENS)
    args=p.parse_args()
    d=Display(args.data,args.fonts)
    for name in args.shots:
        folder=args.dest/name
        folder.mkdir(parents=True,exist_ok=True)
        n=1 if name=="result" else TAKES[name]*FPS
        for i in range(n):
            d.save(name,i/max(n-1,1),folder/f"{i+1:04d}.png")
        print(name,n,flush=True)


if __name__=="__main__":
    main()
