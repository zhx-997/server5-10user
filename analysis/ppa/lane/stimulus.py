"""Four 64-product dots for each layer and each frozen performance set."""
from pathlib import Path
from runpy import run_path
import json

ref=run_path("v4.3/py/scalar_vectors.py")
raw=Path("v2/vec")
manifest=json.loads(Path("v4.3/py/vector_manifest.json").read_text())
profiles=json.loads(Path("v4.3/py/profile42.json").read_text())["profiles"]


def read(path,shift):
    assert ref["digest"](path)==manifest[path.relative_to(raw).as_posix()]
    for word in path.read_text().splitlines():
        n=int(word,16)
        for bits in (n&65535,n>>16):
            yield (ref["quant"](ref["signed"](bits,16),shift)<<shift)&65535


for folder in (raw/"real_speech"/"worst",raw):
    for k,profile in enumerate(profiles):
        sx,sw,_=profile["shifts"]
        x=list(read(folder/f"layer{k:02}_x.hex",sx))
        w=list(read(folder/f"layer{k:02}_w.hex",sw))
        assert len(x)==99*64 and len(w)==64*256
        for row,col in ((0,0),(24,85),(64,170),(98,255)):
            for j in range(64):
                a,b=x[row*64+j]&65534,w[j*256+col]&65528
                print(f"{a:04x}{b:04x}")
