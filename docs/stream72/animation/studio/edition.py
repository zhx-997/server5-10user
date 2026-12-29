import argparse
from fractions import Fraction
from pathlib import Path

import av

from chapters import KEYS, duration
from timing import FPS


TITLES=("语音与输入","处理器发令","总线切换","分包装载","共享存储器应答",
        "四路解码","双页缓冲","并行点积","成对写回","完成确认",
        "读回与激活","投影与残差","关键词输出","逐层对照")


def combine(folder, output):
    sources=[]
    chapters=[]
    elapsed=0
    for i,(name,title) in enumerate(zip(KEYS,TITLES,strict=True)):
        path=folder/f"{i:02d}-{name}.mp4"
        seconds=duration(i)
        with av.open(str(path)) as source:
            video,=source.streams.video
            if (video.width,video.height,video.average_rate,video.frames)!=(1920,1080,FPS,seconds*FPS):
                raise ValueError(path.name)
            if i==0:
                config=video.codec_context.extradata
            if video.codec_context.name!="h264" or video.codec_context.extradata!=config:
                raise ValueError("All clips must use the same H.264 parameters")
        sources.append((path,elapsed))
        chapters.append(dict(id=i,start=1000*elapsed,end=1000*(elapsed+seconds),
                             time_base=Fraction(1,1000),metadata={"title":title}))
        elapsed+=seconds
    output.parent.mkdir(parents=True,exist_ok=True)
    with av.open(str(output),mode="w",options={"movflags":"+faststart"}) as dest:
        dest.metadata["title"]="Stream72 · 从语音输入到关键词识别"
        dest.set_chapters(chapters)
        for i,(path,start) in enumerate(sources):
            with av.open(str(path)) as source:
                video=source.streams.video[0]
                if i==0:
                    target=dest.add_stream_from_template(video)
                offset=Fraction(start)/video.time_base
                if offset.denominator!=1:
                    raise ValueError(video.time_base)
                for packet in source.demux(video):
                    if not packet.size:
                        continue
                    packet.pts+=offset.numerator
                    packet.dts+=offset.numerator
                    packet.stream=target
                    dest.mux(packet)
    with av.open(str(output)) as result:
        marks=result.chapters()
        if result.streams.video[0].frames!=elapsed*FPS or result.duration!=elapsed*1_000_000:
            raise ValueError("Program duration")
        for expected,actual in zip(chapters,marks,strict=True):
            if actual["metadata"]["title"]!=expected["metadata"]["title"]:
                raise ValueError("Chapter title")
            for key in ("start","end"):
                if actual["time_base"]*actual[key]!=expected["time_base"]*expected[key]:
                    raise ValueError("Chapter offset")
    print("CHAPTERS",len(sources),"SECONDS",elapsed,"FRAMES",elapsed*FPS)


if __name__=="__main__":
    p=argparse.ArgumentParser(description="Join the 14 original streams without re-encoding.")
    p.add_argument("folder",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    combine(args.folder,args.output)
