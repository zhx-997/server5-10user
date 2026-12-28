import argparse
import bisect
from pathlib import Path

import numpy as np
import skia as sk

from chip import Chip, project
from encode import encoder, still
from plate import Book, count, cue, ease, num, step
from story import Trace


TIMES=(0,4,8,13,17,21,26)
WHITE=(249,251,255)
BLUE=(137,221,246)
GOLD=(255,207,118)
PALE=(192,210,230)


def ink(c,a=1.,w=0):
    p=sk.Paint(Color=sk.ColorSetARGB(round(255*a),*c),AntiAlias=True)
    if w:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(w)
    return p


def between(a,b,u):
    return a+(b-a)*u


def reading(i,u):
    curves=(
        [(0,1),(.38,1),(.89,53),(1,53)],
        [(0,53),(1,53)],
        [(0,54),(.28,10280),(.50,10557),(.86,15473),(1,16334)],
        [(0,16335),(.42,16408),(.92,17946),(1,17953)],
        [(0,17953),(1,17953)],
        [(0,17954),(.47,34993),(.74,44971),(.9,44981),(1,44991)])
    return round(cue(u,*curves[i]))


class Film:
    def __init__(self,geometry,book,width):
        self.book=book
        self.trace=Trace()
        self.width=width
        self.height=width*9//16
        self.chip=Chip(geometry,width,self.height,self.trace,4)
        self.labels=[
            ("蜂鸟 E203 片上系统","3.48 × 3.48 mm","sw a0, 0(s2)","E203 写入第 2 层启动字","指令紧耦合存储器"),
            ("控制字进入加速器","c_data[1]  =  1","M5  →  M4  →  M3","启动字 0x052322C2","控制桥西侧引脚"),
            ("输入与权重装载","1.48 × 1.48 mm","8 X   /   32 W   /   32 Y","内部单端口 SRAM 共 72 块","输入存储器"),
            ("乘加阵列","197.78 × 197.78 μm","16 列，每列 4 个乘加单元","每个点积累加 64 项乘积","第 0 列的宏单元"),
            ("首个结果字写回","m_data[3]  =  1","M5  →  M6","输出字 0x00090028","金属层间过孔"),
            ("共享存储器","512 KiB","0xA0018000","结果写回 12,672 个字","结果区起点 · Bank 24")]

    def text(self,x,y,s,size,face="cn",col=WHITE,a=1.,right=False,limit=None):
        w=self.book.width(s,face,size)
        if limit and w>limit:
            size=size*limit/w
            w=limit
        self.g.drawString(s,x-(w if right else 0),y+size*.34,self.book.font(face,size),ink(col,a))

    def point(self,p,alpha):
        x,y=project(self.chip.vp,p)
        alpha*=min(step(x,440,560),step(1580-x,0,120),step(y,45,160),step(820-y,0,120))
        if alpha<=0:
            return
        bend_x=min(x-50,542)
        bend_y=between(600,y,.4)
        path=sk.Path()
        path.moveTo(66,600)
        path.lineTo(392,600)
        path.lineTo(bend_x,bend_y)
        path.lineTo(x,y)
        self.g.drawPath(path,ink((0,13,28),alpha*.8,4))
        self.g.drawPath(path,ink(GOLD,alpha,1.9))
        self.g.drawCircle(x,y,11,ink((4,16,32),alpha*.75))
        self.g.drawCircle(x,y,11,ink(GOLD,alpha,2.3))
        self.g.drawCircle(x,y,4,ink(WHITE,alpha))

    def shot(self,i,u,t,cycle):
        s=ease(u)
        chip=self.chip
        bx,by,w,h=chip.bridge
        cx,cy,cw,ch=chip.column
        if i==0:
            focus=chip.points[(2,26)]
            camera=(0,[1740+130*s,1740,0],4710-830*s,-34+23*s,46+19*s,1018,419)
        elif i==1:
            focus=(0,0,1.99)
            camera=(1,[s*2.45-.6,0.,1.55],11.2-5.7*s,-42+33*s,44-19*s,1034,446)
        elif i==2:
            focus=chip.points[(4,4)]
            camera=(0,[bx+w*.48,by+h*.5,0],2300-565*s,-14+16*s,60+13*s,1027,435)
        elif i==3:
            focus=(cx+cw*.5,cy+ch*.5,1.3)
            dest=[between(bx+w*.5,focus[0],s),between(by+h*.5,focus[1],s),0]
            camera=(0,dest,between(1735,354,s),2-23*s,73-26*s,1027,435)
        elif i==4:
            focus=(0,-.34,2.135)
            camera=(2,[.38-.67*s,-.34,1.99],5.55+4.4*s,-21-34*s,27+23*s,1002,421)
        else:
            focus=chip.points[(1,24)]
            camera=(0,[between(1820,1740,s),between(1250,1740,s),0],
                    3330+1380*s,-8-26*s,67-21*s,1018,419)
        mode,*args=camera
        frame=chip.draw(mode,t,cycle,*args,between(.05,1.1,u))
        return frame,focus

    def frame(self,t):
        i=min(5,bisect.bisect_right(TIMES,t)-1)
        start,end=TIMES[i:i+2]
        u=step(t,start,end)
        cycle=reading(i,u)
        buf,focus=self.shot(i,u,t,cycle)
        image=sk.ImageInfo.Make(self.width,self.height,sk.ColorType.kRGBA_8888_ColorType,
                                sk.AlphaType.kOpaque_AlphaType)
        surface=sk.Surface.MakeRasterDirect(image,buf,self.width*4)
        self.g=surface.getCanvas()
        self.g.scale(self.width/1600,self.height/900)
        # The hand-off between vastly different optical scales is a short matched dissolve.
        margin=min(t-start if i else 1,end-t if i<5 else 1)
        alpha=ease(step(margin,0.,.32))
        if margin<.18 and (i not in (2,3) or abs(t-13)>.2):
            self.g.drawRect(sk.Rect.MakeWH(1600,900),ink((5,11,20),.55*(1-ease(margin/.18))))
        self.text(64,61,"Stream72",43,"b")
        self.text(278,61,"/    Nangate45",30,"r",PALE)
        self.text(1536,61,"KWT-1    /    FC1     ·     150 MHz",29,"r",WHITE,right=True)
        title,sub,tag,detail,what=self.labels[i]
        self.text(66,211,f"0{i+1}   /   06",28,"m",GOLD,alpha)
        self.text(64,282,title,51,"head",WHITE,alpha,limit=525)
        self.text(67,363,sub,37,"r" if i in (0,2,3,5) else "m",BLUE,alpha,limit=469)
        self.text(67,428,tag,30,"m" if i!=3 else "cn",WHITE,alpha,limit=480)
        self.text(67,483,detail,27,"cn",PALE,alpha,limit=479)
        call=alpha*ease(step(u,.02,.18))*(1-ease(step(u,.78,1)))
        if i==5:
            call*=1-ease(step(u,.28,.52))
        self.text(67,572,what,26,"strong",GOLD,call)
        self.point(focus,call)
        if i in (1,4):
            px,py=self.chip.positions[(i-1)//3]
            label=f"({px:,.3f}, {py:,.3f}) μm"
            self.text(67,699,label,26,"r",PALE,alpha)
            self.text(67,653,"引脚中心坐标",23,"cn",BLUE,alpha)
        elif i==2:
            self.text(67,669,"已写入共享 SRAM",24,"cn",PALE,alpha)
            self.text(67,719,f"{num(count(self.trace.load[:,0],cycle))}   /   6,932",35,"r",WHITE,alpha)
        elif i==3:
            n=count(self.trace.result[0],cycle)
            self.text(67,669,"第 0 组已完成行数",24,"cn",PALE,alpha)
            self.text(67,719,f"{n}   /   99",35,"r",WHITE,alpha)
        elif i==5:
            self.text(67,669,"已写回结果字",24,"cn",PALE,alpha)
            self.text(67,719,f"{num(count(self.trace.store[:,0],cycle))}   /   12,672",35,"r",WHITE,alpha)
        self.text(65,801,f"T  {num(cycle)}",34,"m",WHITE)
        self.text(1535,800,"GDS 布线与宏单元位置   /   RTL 事件回放",25,"cn",PALE,right=True)
        for j in range(6):
            x=66+j*246
            self.g.drawLine(x,847,x+230,847,ink(PALE,.65,1.4))
            self.g.drawLine(x,847,x+230*step(t,TIMES[j],TIMES[j+1]),847,ink(GOLD,.98,4))
        surface.flushAndSubmit()
        return np.ascontiguousarray(buf[:,:,:3])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("geometry",type=Path)
    p.add_argument("fonts",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--width",type=int,default=1920)
    p.add_argument("--time",type=float,nargs="+")
    args=p.parse_args()
    if args.width%16:
        raise ValueError("Width must be a multiple of 16")
    scene=Film(args.geometry,Book(args.fonts),args.width)
    if args.time:
        for t in args.time:
            still(scene.frame(t),args.out/f"die_{t:05.2f}.png")
        return
    fps=10 if args.out.suffix==".webp" else 30
    with encoder(args.out,scene.width,scene.height,fps,color=True) as sink:
        for frame in range(TIMES[-1]*fps):
            sink.write(scene.frame(frame/fps))
            if frame%fps==0:
                print(f"{frame//fps} / {TIMES[-1]} s",flush=True)


if __name__=="__main__":
    main()
