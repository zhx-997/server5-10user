"""Schedule-only experiment for the unchanged 72-bank datapath.

Concepts: response-based release from XR097/KWT-Stream-Engine and
tile-local packing from gugugugg/kwt-e203-ffn (see the architecture review).
This file models acknowledged words, not execution time or an RTL speedup.
"""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[2]
gold = root/'v4.3/vec/streams'
archive = (Path(__file__).parent/'results.log').read_text()
X,W,B = 0xA0001000,0xA0005000,0xA0016000

def block(words, j, stride, header, base):
    n = words[j*stride]+header
    assert header<n<=stride
    return [(base+4*(j*stride+k),words[j*stride+k]) for k in range(n)]

def first_ready(schedule, needed):
    pending = set(needed)
    for i, (addr,_) in enumerate(schedule,1):
        pending.discard(addr)
        if not pending:
            return i
    raise ValueError('missing dependency')

for label in ('worst','base'):
    section = archive.split(f'BEGIN {label} 3 ')[1].split('END')[0]
    payload = [int(x) for x in re.findall(r' words=(\d+) acks=',section)]
    assert len(payload)==12
    total=before=after=0
    for layer in range(12):
        def read(tag):
            p = gold/label/f'layer{layer:02d}_{tag}.hex'
            return [int(x,16) for x in p.read_text().split()]
        x,w,b = read('x'),read('w'),read('b')
        xs = [v for j in range(4) for v in block(x,j,1024,9,X)]
        ws = [[v for j in range(4*g,4*g+4) for v in block(w,j,256,2,W)] for g in range(16)]
        bs = [[(B+4*j,b[j]) for j in range(16*g,16*g+16)] for g in range(16)]
        current = xs + sum(ws,[]) + sum(bs,[])
        reordered = xs + sum([ws[g]+bs[g] for g in range(16)],[])
        # Explicitly scatter to the same addresses. No duplicated or omitted word.
        assert len(current)==len(dict(current))==len(reordered)==payload[layer]
        assert dict(current)==dict(reordered)
        committed = set()
        pos=0
        for g in range(16):
            needed = {a for a,_ in xs+ws[g]+bs[g]}
            boundary = len(xs)+sum(len(ws[k])+16 for k in range(g+1))
            # Every word becomes visible only after the matching write response.
            while pos<boundary:
                addr,_=reordered[pos]
                assert addr not in committed and not needed.issubset(committed)
                committed.add(addr)
                pos+=1
            assert needed.issubset(committed) and pos==first_ready(reordered,needed)
            if g==0:
                baseline=first_ready(current,needed)
                assert baseline==payload[layer]-240 and pos<baseline
                before+=baseline
                after+=pos
                print(f'FIRST_READY suite={label} layer={layer} current={baseline} grouped={pos} frame={len(current)}')
        total+=len(current)
    print(f'RELEASE_PASS suite={label} groups=192 words={total} current={before} grouped={after}')
