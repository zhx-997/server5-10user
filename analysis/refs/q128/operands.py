import argparse
from pathlib import Path
import sys

import numpy as np

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root/"soc/stream24"))
from weights import load_hex, load_profiles
from column_scales import load, rescale
from vectors import encode14, pack14, require, write_sample
from streams43 import frame
from vector_io import pairs
from numeric_model import encode


def operands(folder, layer):
    src = folder / "vectors" / f"task_{layer:02d}"
    x = load_hex(src/"x.hex", "<i4").astype(np.int64).reshape(99, 64)
    w = load_hex(src/"w.hex", "<i4").astype(np.int64).reshape(256, 64).T
    b = load_hex(src/"b.hex", "<i4").astype(np.int64)
    require(np.all((-32768 <= x) & (x <= 32767)), "Q128 X")
    with np.load(root/"reference/raw/weights"/f"layer{layer:02d}.npz") as model:
        require(np.array_equal(encode(model["w_float"], 16, 16)[0], w), "Q128 weight order")
        require(np.array_equal(encode(model["b_float"], 32, 27)[0], b), "Q128 bias scale")
    raw = np.loadtxt(src/"expected.hex", dtype="<u8", converters={0: lambda s: int(s, 16)})
    raw = raw.view("<i8").reshape(99, 256)
    require(np.array_equal(x @ w + b, raw), (layer, "Q128 raw dot products"))
    y16 = np.clip(np.rint(raw.astype(np.float64)/32768.), -32768, 32767).astype(np.int64)
    expected = load_hex(folder/"output/expected_q16"/f"task_{layer:02d}.hex", "<u4")
    require(np.array_equal(pairs(y16), expected), (layer, "Q128 packed output"))
    return x, w, b, y16


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--weight-bits", type=int, choices=(11,12))
    p.add_argument("--output-bits", type=int, choices=(14,16), default=14)
    p.add_argument("--scales", type=Path)
    a = p.parse_args()
    if a.scales and (a.weight_bits != 11 or a.output_bits != 14):
        p.error("column scales require W11 and 14-bit outputs")
    table = load(a.scales) if a.scales else None
    data = []
    for i, profile in enumerate(load_profiles(a.weight_bits)):
        x, w, b, _ = operands(a.source, i)
        if table is not None:
            w,b = rescale(w,b,table[i])
        px, pw, pb, acc, y = frame(x, w, b, profile)[:5]
        writeback = pairs(y) if a.output_bits == 16 else pack14(encode14(acc)[0])
        data.append(dict(x=px, w=pw, b=pb, y=writeback))
    a.dest.mkdir(parents=True)
    for i, item in enumerate(data):
        write_sample(a.dest, i, item)
    print("Q128_VERIFIED layers=12 raw=304128 packed=152064")


if __name__ == "__main__":
    main()
