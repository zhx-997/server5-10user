import argparse
from contextlib import contextmanager
from pathlib import Path
import subprocess

import cv2
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

from timing import FPS, PROGRAM, SHOTS, TAKES

# Source-frame ranges (start, stop, step) for the 12 fps edit. Keep the
# macro passes at real speed and match the closing and opening camera poses.
EXCERPT = {
    "bench": (0, 90, 3),
    "features": (54, 94, 2),
    "package": (12, 100, 2),
    "bonds": (6, 42, 2),
    "die": (25, 61, 2),
    "control": (21, 49, 2),
    "array": (31, 67, 2),
    "write": (12, 40, 2),
    "memory": (30, 66, 2),
    "tail": (33, 144, 3),
    "result": (15, 144, 4),
}


def clip(folder, name):
    sequence=folder/name
    frames=[sequence/f"{i:04d}.png" for i in range(TAKES[name]*FPS)]
    if sorted(sequence.glob("*.png"))!=frames:
        raise ValueError(f"Incomplete camera pass: {name}")
    return frames


def grade(image):
    # AgX is already applied by Cycles. Diffuse only the brightest reflections.
    b,g,r = cv2.split(image)
    hot = cv2.subtract(cv2.max(cv2.max(b,g),r),214)
    blur = cv2.GaussianBlur(cv2.resize(hot,(480,270),interpolation=cv2.INTER_AREA),(0,0),4.7)
    bloom = cv2.cvtColor(cv2.resize(blur,(1920,1080),interpolation=cv2.INTER_LINEAR),cv2.COLOR_GRAY2BGR)
    return cv2.addWeighted(image,1.,bloom,.24,0.)


def read(path):
    image=cv2.imdecode(np.fromfile(path,dtype="u1"),cv2.IMREAD_COLOR)
    if image is None or image.shape!=(1080,1920,3):
        raise ValueError(path)
    return grade(image)


@contextmanager
def movie(path, master, rate=7600, captions=None):
    args=[get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-nostdin","-y",
          "-f","rawvideo","-pixel_format","bgr24","-s","1920x1080","-framerate",str(FPS),
          "-i","pipe:0"]
    if captions is not None:
        args.extend(["-i",str(captions),"-map","0:v:0","-map","1:s:0","-c:s","mov_text",
                     "-metadata:s:s:0","language=zho","-metadata:s:s:0","handler_name=简体中文",
                     "-disposition:s:0","0"])
    args+=["-map_metadata","-1","-an","-c:v","libx264","-preset","slow",
          "-threads","4","-crf","15" if master else "19","-g",str(FPS*2),
          "-vf","scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
          "-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709",
          "-movflags","+faststart"]
    if not master:
        args.extend(["-maxrate",f"{rate}k","-bufsize","11000k"])
    with subprocess.Popen([*args,str(path)],stdin=subprocess.PIPE) as child:
        try:
            yield child.stdin
        finally:
            child.stdin.close()
        code=child.wait()
        if code:
            raise subprocess.CalledProcessError(code,args)


def preview(folder,dest,width,quality):
    if width%16:
        raise ValueError("The width must be a multiple of 16")
    if tuple(EXCERPT)!=tuple(SHOTS) or sum(len(range(*r)) for r in EXCERPT.values())!=22*12:
        raise ValueError("Preview must contain all eleven shots in 22 seconds")
    height=width*9//16
    args=[get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-nostdin","-y",
          "-f","rawvideo","-pixel_format","bgr24","-s",f"{width}x{height}","-framerate","12",
          "-i","pipe:0","-an","-map_metadata","-1","-c:v","libwebp_anim",
          "-q:v",str(quality),"-compression_level","5","-loop","0",str(dest/"keyword.webp")]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as child:
        try:
            for shot,cut in EXCERPT.items():
                paths=clip(folder,shot)
                for i in range(*cut):
                    path=paths[i]
                    frame=read(path)
                    child.stdin.write(cv2.resize(frame,(width,height),interpolation=cv2.INTER_AREA))
        finally:
            child.stdin.close()
        code=child.wait()
        if code:
            raise subprocess.CalledProcessError(code,args)
    poster=read(clip(folder,"package")[83])
    ok,jpeg=cv2.imencode(".jpg",cv2.resize(poster,(1440,810),interpolation=cv2.INTER_AREA),
                         [cv2.IMWRITE_JPEG_QUALITY,95])
    if not ok:
        raise RuntimeError("poster")
    jpeg.tofile(dest/"keyword.jpg")


def main():
    p=argparse.ArgumentParser(description="Assemble the 74-second Cycles film or the README cut.")
    p.add_argument("frames",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("--details",type=Path)
    p.add_argument("--master",action="store_true")
    p.add_argument("--preview",action="store_true")
    p.add_argument("--width",type=int,default=832)
    p.add_argument("--quality",type=int,default=68)
    a=p.parse_args()
    cv2.setNumThreads(2)
    a.dest.mkdir(parents=True,exist_ok=True)
    if a.preview:
        preview(a.frames,a.dest,a.width,a.quality)
        print("WEBP",sum(len(range(*r)) for r in EXCERPT.values()),"frames")
        return
    if not a.details:
        p.error("Provide the additional signal, memory and instrument shots with --details")
    if set(PROGRAM)!=set(TAKES)-{"chainview"} or sum(TAKES[s] for s in PROGRAM)!=74:
        raise ValueError("The recognition film needs the complete single-layer sequence")
    sequence={name:clip(a.frames if name in SHOTS else a.details,name) for name in PROGRAM}
    target=a.dest/("keyword-master.mp4" if a.master else "keyword.mp4")
    with movie(target,a.master,5600,Path(__file__).with_name("keyword.zh.vtt")) as video:
        for name,frames in sequence.items():
            for frame in frames:
                video.write(read(frame))
            print("CUT",name,TAKES[name]*FPS,flush=True)
    print("MP4",target.name,target.stat().st_size,flush=True)


if __name__=="__main__":
    main()
