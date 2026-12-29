import argparse
from pathlib import Path
import sys

import cv2
import numpy as np
import skia as sk

from assemble import movie, read
from timing import FPS, SHOTS, TAKES

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from encode import encoder
from plate import Book, INK, MID, PALE, PAPER, RULE, Plate, ease, matrix, matrix_picture, num, step
from story import LENGTH, NAMES, Scene, Trace


# Negative indices are reserved for the system overview.
KEYS=("input", *NAMES[1:], "series")
SECONDS=(10,*LENGTH[1:],12)
STILLS=(9.32,7.51,2.76,6.06,6.36,1.58,4.12,9.15,2.87,7.76,2.75,9.60,8.8,10.65)
MONTAGE=(
    ("bench","features",None),
    ("package","bonds","control",None),
    ("c_ready",None),
    ("p_valid",None),
    ("m_ready",None),
    ("stripes",None),
    ("buffers",None),
    ("array",None),
    ("write","memory",None),
    ("c_rsp",None),
    ("readout",None),
    ("fc2view",None),
    ("tail",None,"result"),
    ("die",None,"chainview"),
)


def duration(stage):
    return sum(SECONDS[stage] if item is None else TAKES[item]-(3 if item=="tail" else 0)
               for item in MONTAGE[stage])


class Records(Trace):
    def __init__(self):
        super().__init__()
        raw=self.host["x"]
        self.fixed=np.clip(np.rint(raw.astype("f8")*2048),-32768,32767).astype("i8")
        sx=(int(self.launch[0,2])>>12)&15
        if sx!=2:
            raise ValueError("Layer 2 compression")
        self.code=np.clip((self.fixed+2)//4,-8192,8191)
        np.testing.assert_array_equal(self.code*4,self.x)
        mfcc=self.host["features"].T[::-1].astype("f8")
        normalized=(mfcc-mfcc.mean(1,keepdims=True))/np.maximum(mfcc.std(1,keepdims=True),1e-6)
        self.mfcc=matrix_picture(np.clip(.5+.16*normalized,0.,1.))
        self.xfloat=matrix_picture(.5+.5*raw/np.max(np.abs(raw)))
        self.serial=self.recognition["runs"]["all"]["tasks"]
        if [r["layer"] for r in self.serial]!=list(range(12)):
            raise ValueError("Serial run not in layer order")


class Supplement(Plate):
    def show(self,picture,x,y,w,h,u,axis):
        self.rect(x,y,w,h,PALE)
        if u>0:
            self.g.save()
            self.g.clipRect(sk.Rect.MakeXYWH(x,y,w*(u if axis==0 else 1),h*(u if axis==1 else 1)))
            matrix(self.g,picture,x,y,w,h)
            self.g.restore()
        self.rect(x,y,w,h,None,INK)
        if 0<u<1:
            if axis==0:
                self.cursor(x+u*w,y-8,y+h+5)
            else:
                self.line(x-4,y+u*h,x+w+4,y+u*h,3)

    def input(self,d,t):
        self.head("从一秒语音到第 2 层输入","Speech Commands V2    /    yes    /    16 kHz")
        n=min(98,1+int(98*step(t,.3,4.25)))
        reveal=ease(step(t,4.25,6.45))
        for x,title in ((275,"语音包络"),(838,"声学特征"),(1376,"第 2 层的 FC1 输入")):
            self.text(x,155,title,31,"strong")
        self.line(62,344,488,344,1.55,134)
        for i,v in enumerate(d.host["envelope"]):
            x=62+426*(i+.5)/320
            h=max(.7,132*float(v))
            self.line(x,344-h,x,344+h,1.45,INK if i/320<=(n+2)/100 else 167)
        pos=62+(n-1)*4.26
        self.rect(pos,218,12.78,252,None,INK,1.9)
        self.line(pos+6.39,194,pos+6.39,215,1.5)
        self.mono(275,516,f"{10*(n-1):03d} – {10*(n+2):04d} ms",27)
        self.arrow(507,344,582,344)
        self.show(d.mfcc,603,217,470,254,n/98,0)
        self.mono(838,516,f"MFCC   {n:02d} / 98   ×   40",27)
        self.arrow(1094,344,1181,344)
        self.show(d.xfloat,1203,198,346,292,reveal,1)
        self.mono(1376,516,"X   99 × 64",27)
        self.line(47,555,1553,555,1.8,132)
        xs=(216,605,1000,1385)
        labels=("第 1 行、第 0 列","定点整数 F11","按步长 4 量化","解码后乘 4")
        values=(f"{d.host['x'][1,0]:.7f}",str(d.fixed[1,0]),str(d.code[1,0]),str(d.x[1,0]))
        for i,(x,label,value) in enumerate(zip(xs,labels,values,strict=True)):
            on=t>=6.53+.76*i
            self.text(x,603,label,29,"strong" if on else "cn",INK if on else MID)
            if on:
                self.mono(x,671,value,35)
            else:
                self.line(x-90,672,x+90,672,1.5,RULE)
            if i:
                self.arrow((xs[i-1]+x)/2-42,670,(xs[i-1]+x)/2+42,670,2,INK if on else 182)
        if t<4.25:
            caption="每帧覆盖 30 ms，相邻帧起点相距 10 ms。每帧计算 40 个倒谱系数"
        elif t<6.6:
            caption="加入分类标记后共有 99 行。前序编码器和第 2 层注意力共同决定此处的输入"
        else:
            caption="本层将定点整数按 4 的倍数取整。第 1 行解码后的首项为 −2,796"
        self.footer(t,10,("分帧与特征","前序网络","定点编码"),caption,(4.25,2.35,3.4))

    def series(self,d,t):
        self.head("同一条语音的十二次 FC1 计算","KWT-1    /    yes    /    12 × FC1")
        complete=min(12,int(13*step(t,.08,8.62)))
        self.text(74,151,"层号",27,"strong",align="left")
        self.text(456,151,"各次 FC1 的计时窗口",30,"strong")
        self.text(855,151,"周期",27,"strong",align="right")
        for j,task in enumerate(d.serial):
            y=208+40.4*j
            live=j<complete
            self.mono(100,y,f"{j:02d}",26,gray=INK if live else 150)
            self.line(161,y,730,y,1.5,207)
            if live:
                width=569*task["cycles"]/50000
                self.rect(161,y-9,width,18,INK if j+1==complete else 96)
                self.mono(858,y,num(task["cycles"]),27,align="right")
        self.line(905,130,905,716,1.7,154)
        self.text(1236,156,"主机逐层读回结果",31,"strong")
        self.text(958,240,"已完成",27,align="left")
        self.mono(1524,240,f"{complete:02d} / 12",32,align="right")
        for i,(key,label) in enumerate((("cycles","累计周期"),("writes","写入字数"))):
            self.text(958,310+70*i,label,27,align="left")
            self.mono(1524,310+70*i,num(sum(a[key] for a in d.serial[:complete])),35,align="right")
        self.line(956,431,1528,431,1.5,RULE)
        self.text(964,480,"FC1 计算方式",26,"strong",align="left")
        self.text(1527,480,"yes  /  Softmax",28,"b",align="right")
        for i,(key,label) in enumerate((("float","全浮点"),("one","仅第 2 层使用 RTL"),("all","逐层使用 RTL"))):
            y=543+60*i
            on=key!="all" or complete==12
            self.text(962,y,label,27,"strong" if i==2 else "cn",INK if on else MID,align="left")
            if on:
                row=d.recognition["runs"][key]
                score=row["softmax"][d.recognition["classes"].index("yes")]
                self.mono(1525,y,f"{score:.6%}",28,align="right")
        if complete==12:
            sentence="三次实验都输出 yes。累计周期只统计 12 次 FC1 任务"
        elif complete>=3:
            sentence="后续层的输入包含前序层的定点误差。每层的结果都经 SRAM 读回"
        else:
            sentence="主机计算注意力等其余算子，把每层的 FC1 输入分别交给整机仿真"
        self.footer(t,12,("前两层","第 2 至 11 层","比较分类结果"),sentence,(2.06,5.91,4.03))


def draw(canvas,book,d,index,t):
    if index==0:
        Supplement(canvas,book).input(d,t)
    elif index==13:
        Supplement(canvas,book).series(d,t)
    else:
        Scene(canvas,book,d,max(0,index),t).draw()


def plate(book,d,index,t,w):
    h=w*9//16
    pixels=np.full((h,w),255,dtype="u1")
    surface=sk.Surface.MakeRasterDirect(sk.ImageInfo.Make(
        w,h,sk.ColorType.kGray_8_ColorType,sk.AlphaType.kOpaque_AlphaType),pixels,w)
    canvas=surface.getCanvas()
    canvas.scale(w/1600,w/1600)
    draw(canvas,book,d,index,t)
    surface.flushAndSubmit()
    return pixels


def posters(dest,book,d):
    folder=dest/"plates"
    folder.mkdir(parents=True,exist_ok=True)
    for stage in range(-1,14):
        name="overview" if stage<0 else KEYS[stage]
        time=12.36 if stage<0 else STILLS[stage]
        stream=sk.FILEWStream(str(folder/f"{name}.svg"))
        canvas=sk.SVGCanvas.Make(sk.Rect.MakeWH(1600,900),stream,sk.SVGCanvas.kConvertTextToPaths_Flag)
        draw(canvas,book,d,stage,time)
        del canvas
        stream.flush()
        del stream
        print("SVG",name,time,flush=True)


def extra_loops(dest,book,d):
    palette=np.rint(np.rint(np.arange(256)/255*40)*255/40).astype("u1")
    for i in (0,13):
        name=KEYS[i]
        with encoder(dest/"media"/f"{name}.gif",1120,630,12.5) as sink:
            for k in range(round(SECONDS[i]*12.5)):
                sink.write(palette[plate(book,d,i,k/12.5,1120)])
        print("GIF",name,SECONDS[i],flush=True)


def render_take(dest,book,d,index,frames,details):
    folder=dest/"media"/"stages"
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/f"{index:02d}-{KEYS[index]}.mp4"
    written=0
    with movie(path,False) as sink:
        for name in MONTAGE[index]:
            if name is None:
                for k in range(SECONDS[index]*FPS):
                    image=plate(book,d,index,k/FPS,1920)
                    sink.write(cv2.cvtColor(image,cv2.COLOR_GRAY2BGR))
                    written+=1
            else:
                source=(frames if name in SHOTS else details)/name
                files=[source/f"{k:04d}.png" for k in range(TAKES[name]*FPS)]
                if sorted(source.glob("*.png"))!=files:
                    raise ValueError(f"Incomplete camera pass: {name}")
                for file in files[3*FPS if name=="tail" else 0:]:
                    sink.write(read(file))
                    written+=1
    if written!=duration(index)*FPS:
        raise ValueError(index)
    print("STAGE",path.name,duration(index),written,path.stat().st_size,flush=True)


def main():
    p=argparse.ArgumentParser(description="Build the numbered README chapters.")
    p.add_argument("fonts",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("--plates",action="store_true")
    p.add_argument("--loops",action="store_true")
    p.add_argument("--stages",nargs="+",type=int,choices=range(14))
    p.add_argument("--frames",type=Path)
    p.add_argument("--details",type=Path)
    a=p.parse_args()
    if not (a.plates or a.loops or a.stages):
        p.error("Select --plates, --loops or --stages")
    if a.stages and not (a.frames and a.details):
        p.error("Supply --frames and --details for the camera passes")
    cv2.setNumThreads(2)
    d=Records()
    book=Book(a.fonts)
    if a.plates:
        posters(a.dest,book,d)
    if a.loops:
        extra_loops(a.dest,book,d)
    for i in a.stages or ():
        render_take(a.dest,book,d,i,a.frames,a.details)


if __name__=="__main__":
    main()
