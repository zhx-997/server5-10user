import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import skia as sk


W, H = 1600, 900
INK, MID, RULE, PALE, PAPER = 15, 89, 155, 237, 255


def clamp(x):
    return max(0., min(1., float(x)))


def step(t, a, b):
    return clamp((t-a)/(b-a))


def ease(t):
    u = clamp(t)
    return u*u*(3-2*u)


def cue(t, *points):
    return float(np.interp(t, *zip(*points)))


def count(values, cycle):
    return int(np.searchsorted(values,cycle,side="right"))


def num(i):
    return f"{int(i):,}"


def word(i):
    return f"0x{int(i):08X}"


def at(points, part):
    lengths = [math.dist(a,b) for a,b in zip(points,points[1:])]
    distance = clamp(part)*sum(lengths)
    for i,length in enumerate(lengths):
        if distance <= length and length:
            u = distance/length
            return tuple(v+(w-v)*u for v,w in zip(points[i],points[i+1]))
        distance -= length
    return points[-1]


@lru_cache(maxsize=512)
def paint(gray, width=0, dashed=False, aa=True):
    g = int(gray)
    pen = sk.Paint(AntiAlias=aa, Color=sk.ColorSetRGB(g,g,g))
    if width:
        pen.setStyle(sk.Paint.kStroke_Style)
        pen.setStrokeWidth(width)
        pen.setStrokeJoin(sk.Paint.kRound_Join)
    if dashed:
        pen.setPathEffect(sk.DashPathEffect.Make([10,7],0))
    return pen


class Book:
    def __init__(self, directory):
        folder = Path(directory)
        cjk = sk.Typeface.MakeFromFile(str(folder/"NotoSerifSC-VF.ttf"))
        if cjk is None:
            raise FileNotFoundError(folder/"NotoSerifSC-VF.ttf")
        v=sk.FontArguments.VariationPosition
        self.faces={}
        for tag,weight in (("cn",520),("head",710),("strong",650)):
            coords=v.Coordinates([v.Coordinate(0x77676874,weight)])
            self.faces[tag]=cjk.makeClone(sk.FontArguments().setVariationDesignPosition(v(coords)))
        for key,name in (("r","times"),("i","timesi"),("b","timesbd"),
                         ("m","consola"),("mb","consolab")):
            self.faces[key]=sk.Typeface.MakeFromFile(str(folder/f"{name}.ttf"))
            if self.faces[key] is None:
                raise FileNotFoundError(name)

    @lru_cache(maxsize=1024)
    def font(self, face, size):
        f=sk.Font(self.faces[face],size)
        f.setSubpixel(True)
        f.setHinting(sk.FontHinting.kNone)
        f.setLinearMetrics(True)
        f.setEdging(sk.Font.Edging.kAntiAlias)
        return f

    @lru_cache(maxsize=8192)
    def width(self, content, face, size):
        font=self.font(face,size)
        if 0 in font.textToGlyphs(content):
            raise ValueError(f"Missing glyph, {face}: {content}")
        return font.measureText(content)


class Plate:
    def __init__(self, canvas, book):
        self.g=canvas
        self.book=book

    def line(self, x, y, x1, y1, width=2, gray=INK, dash=False):
        self.g.drawLine(x,y,x1,y1,paint(gray,width,dash))

    def wire(self, points, width=2, gray=INK, dash=False, arrow=0):
        path=sk.Path()
        path.moveTo(*points[0])
        for pt in points[1:]:
            path.lineTo(*pt)
        self.g.drawPath(path,paint(gray,width,dash))
        if arrow:
            x0,y0=points[-2]
            x,y=points[-1]
            self.tip(x,y,math.atan2(y-y0,x-x0),arrow,gray)

    def tip(self,x,y,angle,size=12,gray=INK):
        c,s=math.cos(angle)*size,math.sin(angle)*size
        p=sk.Path()
        p.moveTo(x,y)
        p.lineTo(x-c+.38*s,y-s-.38*c)
        p.lineTo(x-.80*c,y-.80*s)
        p.lineTo(x-c-.38*s,y-s+.38*c)
        p.close()
        self.g.drawPath(p,paint(gray))

    def arrow(self,x,y,x1,y1,width=2.4,gray=INK,dash=False,tip=14):
        self.wire([(x,y),(x1,y1)],width,gray,dash,tip)

    def rect(self,x,y,w,h,fill=None,stroke=None,lw=1.8,aa=True):
        if w<=0 or h<=0:
            return
        area=sk.Rect.MakeXYWH(float(x),float(y),float(w),float(h))
        if fill is not None:
            self.g.drawRect(area,paint(fill,aa=aa))
        if stroke is not None:
            self.g.drawRect(area,paint(stroke,lw))

    def dot(self,x,y,r=6,fill=INK,stroke=None,lw=2):
        if fill is not None:
            self.g.drawCircle(x,y,r,paint(fill))
        if stroke is not None:
            self.g.drawCircle(x,y,r,paint(stroke,lw))

    def text(self,x,y,s,size=30,face="cn",gray=INK,align="center",limit=None,back=False):
        s=str(s)
        width=self.book.width(s,face,size)
        if limit is not None and width>limit:
            size=round(size*limit/width,1)
            width=self.book.width(s,face,size)
        left=x-width*{"left":0,"center":.5,"right":1}[align]
        if back:
            self.rect(left-9,y-size*.6,width+18,size*1.2,PAPER)
        baseline=y+size*(.346 if face in ("cn","head","strong") else .325)
        self.g.drawString(s,left,baseline,self.book.font(face,size),paint(gray))
        return width

    def mono(self,x,y,s,size=28,**args):
        return self.text(x,y,s,size,"m",**args)

    def badge(self,x,y,number,on=False,r=17):
        self.dot(x,y,r,INK if on else PAPER,INK,2)
        self.text(x,y-.5,str(number),r*1.45,"b",PAPER if on else INK)

    def bar(self,x,y,w,h,progress,label,sz,face):
        self.rect(x,y,w,h,PALE,INK,1.5)
        self.text(x+w*.5,y+h*.49,label,sz,face,INK)
        if progress<=0:
            return
        self.g.save()
        self.g.clipRect(sk.Rect.MakeXYWH(float(x),float(y),float(w*min(1,progress)),float(h)))
        self.rect(x,y,w,h,INK)
        self.text(x+w*.5,y+h*.49,label,sz,face,PAPER)
        self.g.restore()

    def packet(self,points,u,r=8):
        x,y=at(points,u)
        self.dot(x,y,r+2.6,PAPER)
        self.dot(x,y,r)

    def flow(self,points,phase,active=True,dash=False,n=1,thick=3):
        self.wire(points,thick if active else 1.8,INK if active else 155,dash,14)
        if active:
            for k in range(n):
                self.packet(points,(phase+k/n)%1)

    def head(self,title,sub,number=None):
        self.g.clear(sk.ColorWHITE)
        x=46
        if number is not None:
            self.text(x,47,f"{number:02}",43,"b",INK,"left")
            self.line(x+68,26,x+68,70,1.7,110)
            x+=96
        self.text(x,46,title,44,"head",align="left",limit=934)
        self.text(1554,48,sub,32,"r",align="right",limit=550)
        self.line(46,87,1554,87,2.8)
        self.line(46,95,1554,95,1.3,80)

    def navigation(self,t,durations,labels):
        edge=46
        gap=14
        unit=(W-2*edge+gap)/len(labels)
        elapsed=0
        for i,(label,dur) in enumerate(zip(labels,durations,strict=True)):
            first=elapsed
            elapsed+=dur
            selected=first<=t<elapsed or (i==len(labels)-1 and t>=elapsed)
            x=edge+unit*i
            self.line(x,819,x+unit-gap,819,1.7,146)
            if t>=first:
                self.rect(x,816,(unit-gap)*step(t,first,elapsed),6,INK)
            cx=x+(unit-gap)*.5
            if selected:
                tw=self.book.width(label,"strong",29)
                self.dot(cx-tw/2-14,860,5.5)
            self.text(cx+int(selected)*7,859,label,29 if selected else 27,
                      "strong" if selected else "cn",INK if selected else 93)

    def footer(self,t,length,parts,sentence,durations=None):
        self.text(800,768,sentence,30,"strong",limit=1490)
        self.navigation(t,durations or (length/len(parts),)*len(parts),parts)

    def block(self,x,y,w,h,title,sub="",selected=False,sz=31):
        self.rect(x,y,w,h,INK if selected else PAPER,INK,2.1)
        self.text(x+w/2,y+h/2-(17 if sub else 0),title,sz,"strong",
                  PAPER if selected else INK,limit=w-20)
        if sub:
            self.mono(x+w/2,y+h/2+23,sub,25,gray=PAPER if selected else 63,limit=w-20)

    def bracket(self,x,y,w,h,margin=10,gray=INK):
        self.wire([(x+margin,y),(x,y),(x,y+h),(x+margin,y+h)],2.4,gray)
        self.wire([(x+w-margin,y),(x+w,y),(x+w,y+h),(x+w-margin,y+h)],2.4,gray)

    def dimension(self,x,x2,y,label,sz=26):
        self.line(x,y-7,x,y+7,1.6)
        self.line(x2,y-7,x2,y+7,1.6)
        self.line(x,y,x2,y,1.4)
        self.tip(x,y,math.pi,11)
        self.tip(x2,y,0,11)
        self.text((x+x2)/2,y,label,sz,"r",limit=x2-x-38,back=True)

    def signal(self,x,y,dx,bits,amp=28):
        pts=[(x,y-amp*int(bits[0]))]
        for i,bit in enumerate(bits):
            pts.extend([(x+i*dx,y-amp*int(bit)),(x+(i+1)*dx,y-amp*int(bit))])
        self.wire(pts,2.5)

    def cursor(self,x,y0,y1):
        self.line(x,y0,x,y1,2.5)
        self.tip(x,y0+10,math.pi/2,17)
        self.dot(x,y1,4.3)


def matrix_picture(values,levels=24):
    # A recorded vector picture of the cells, with the same scale on every frame.
    rows,cols=values.shape
    q=np.rint(np.clip(values,0,1)*(levels-1)).astype("i4")
    recorder=sk.PictureRecorder()
    canvas=recorder.beginRecording(sk.Rect.MakeWH(cols,rows))
    for i in range(levels):
        p=sk.Path()
        for r,c in zip(*np.where(q==i)):
            p.addRect(sk.Rect.MakeXYWH(float(c),float(r),1,1))
        canvas.drawPath(p,paint(round(251-233*i/(levels-1)),aa=False))
    return recorder.finishRecordingAsPicture()


def matrix(g,pic,x,y,w,h):
    g.save()
    g.translate(x,y)
    g.scale(w/pic.cullRect().width(),h/pic.cullRect().height())
    g.drawPicture(pic)
    g.restore()
