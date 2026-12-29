import argparse
from pathlib import Path

import numpy as np
import skia as sk

from encode import encoder, still
from plate import Book, W, H
from story import Scene, Trace, LENGTH, NAMES


def frame(book,trace,index,t,width):
    height=width*9//16
    pixels=np.full((height,width),255,dtype=np.uint8)
    info=sk.ImageInfo.Make(width,height,sk.ColorType.kGray_8_ColorType,sk.AlphaType.kOpaque_AlphaType)
    surface=sk.Surface.MakeRasterDirect(info,pixels,width)
    g=surface.getCanvas()
    g.scale(width/W,height/H)
    Scene(g,book,trace,index,t).draw()
    surface.flushAndSubmit()
    return pixels


def vector(book,trace,index,t,path):
    stream=sk.FILEWStream(str(path))
    canvas=sk.SVGCanvas.Make(sk.Rect.MakeWH(W,H),stream,sk.SVGCanvas.kConvertTextToPaths_Flag)
    Scene(canvas,book,trace,index,t).draw()
    del canvas
    stream.flush()


def main():
    p=argparse.ArgumentParser(description="Render the Stream72 and KWT-1 trace views.")
    p.add_argument("fonts",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--scene",type=int,nargs="+",default=list(range(len(NAMES))))
    p.add_argument("--format",choices=["gif","mp4","still","svg"],required=True)
    p.add_argument("--time",nargs="+",type=float,default=[1.2])
    p.add_argument("--width",type=int)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    book=Book(args.fonts)
    d=Trace()
    gif=args.format=="gif"
    width=args.width or (1120 if gif else 1920)
    fps=12.5 if gif else 30
    if width%16:
        raise ValueError("Use a width divisible by 16.")
    palette=np.rint(np.rint(np.arange(256)/255*40)*255/40).astype("u1")
    if args.format=="mp4":
        output=args.out/("execution.mp4" if len(args.scene)>1 else f"{NAMES[args.scene[0]]}.mp4")
        with encoder(output,width,width*9//16,fps) as sink:
            for i in args.scene:
                for k in range(round(fps*LENGTH[i])):
                    sink.write(frame(book,d,i,k/fps,width))
                print("VIDEO",NAMES[i],LENGTH[i],flush=True)
        return
    for i in args.scene:
        if gif:
            output=args.out/f"{NAMES[i]}.gif"
            with encoder(output,width,width*9//16,fps) as sink:
                for k in range(round(fps*LENGTH[i])):
                    pixels=frame(book,d,i,k/fps,width)
                    sink.write(palette[pixels])
            print("LOOP",output,output.stat().st_size,flush=True)
        else:
            for t in args.time:
                if not 0<=t<=LENGTH[i]:
                    raise ValueError((i,t))
                name=f"{i:02d}_{t:05.2f}"
                if args.format=="svg":
                    vector(book,d,i,t,args.out/(name+".svg"))
                else:
                    still(frame(book,d,i,t,width),args.out/(name+".png"))


if __name__=="__main__":
    main()
