from contextlib import contextmanager
from pathlib import Path
import subprocess

from imageio_ffmpeg import get_ffmpeg_exe
import numpy as np
from PIL import Image


@contextmanager
def encoder(path,width,height,fps,*,color=False):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    command=[get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-nostdin","-y",
             "-f","rawvideo","-pixel_format","rgb24" if color else "gray",
             "-video_size",f"{width}x{height}","-framerate",str(fps),"-i","pipe:0",
             "-an","-map_metadata","-1"]
    if path.suffix==".gif":
        command+=["-c:v","gif","-pix_fmt","gray","-gifflags","+offsetting+transdiff","-loop","0"]
    elif path.suffix==".webp":
        command+=["-c:v","libwebp_anim","-q:v","70","-compression_level","5","-loop","0"]
    elif path.suffix==".mp4":
        command+=["-c:v","libx264","-threads","3","-preset","medium","-crf","21" if color else "16",
                  "-vf","scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
                  "-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709",
                  "-movflags","+faststart","-g",str(2*int(fps))]
    else:
        raise ValueError(path)
    with subprocess.Popen([*command,path],stdin=subprocess.PIPE) as process:
        try:
            yield process.stdin
        finally:
            process.stdin.close()
        code=process.wait()
        if code:
            raise subprocess.CalledProcessError(code,command)


def still(array,path):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(array).save(path)
