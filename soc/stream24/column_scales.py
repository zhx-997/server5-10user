import argparse
import json
from pathlib import Path

import numpy as np

from vectors import ROOT, encode14, pack14, require, sha, unpack14, write_sample
from weights import load_profiles, load_hex
from numeric_model import encode
from rice import choose_k
from streams43 import frame

REF = ROOT/"reference"
MULTIPLIERS = np.arange(257, 513, dtype=np.int64)


def parameters(layer):
    with np.load(REF/f"raw/weights/layer{layer:02d}.npz", allow_pickle=False) as data:
        w = encode(data["w_float"], 16, 16)[0]
        b = encode(data["b_float"], 32, 27)[0]
    return w, b


def measures(w):
    # Model unit-variance inputs. Express the F10 rounding variance in
    # F11 weight-code units: a two-unit step gives a variance of 4/12.
    target = w.astype(np.float64)/32
    scales = MULTIPLIERS/512.
    error = np.empty((256, 256))
    bits = np.empty((256, 256), dtype=np.int64)
    for offset in range(0, 256, 16):
        cols = slice(offset, offset+16)
        z = target[:,cols,None]
        q = np.clip(np.rint(z*scales), -1024, 1023)
        error[:,cols] = (np.sum((q/scales-z)**2, axis=0) + (1/3)/scales**2).T
        bits[:,cols] = choose_k(q.astype(np.int64), 5, 0)[1].T
    return error, bits, float(np.sum(target**2))


def fit():
    # Only the frozen weights enter this calculation. Each layer may use a
    # quarter of the distance from its lowest modeled distortion to the
    # largest such minimum. The bit penalty is shared across its columns.
    costs = [measures(parameters(i)[0]) for i in range(12)]
    best = np.asarray([d.min(axis=0).sum()/energy for d,_,energy in costs])
    limits = best + (best.max()-best)/4
    table = np.empty((12, 256), dtype=np.uint8)
    cols = np.arange(256)
    for i, (distortion, length, energy) in enumerate(costs):
        lo, hi = 0., 8.
        index = np.argmin(distortion, axis=0)
        for _ in range(25):
            penalty = (lo+hi)/2
            candidate = np.argmin(distortion+penalty*length, axis=0)
            if distortion[candidate,cols].sum()/energy <= limits[i]:
                lo, index = penalty, candidate
            else:
                hi = penalty
        require(distortion[index,cols].sum()/energy <= limits[i], i)
        table[i] = 512-MULTIPLIERS[index]
    return table


def load(path):
    data = np.load(path, allow_pickle=False)
    require(data.dtype == np.uint8 and data.shape == (12, 256), "one scale byte per column")
    return data


def rescale(w, b, row):
    require(w.shape == (64, 256) and b.shape == row.shape == (256,), "channel shape")
    m = 512-row.astype(np.int64)
    # These integer products are exact in float64. Round once to 11 bits
    # before encoding at the original transport shift of five.
    q = np.rint(w.astype(np.int64)*m/16384).astype(np.int64)
    bias = np.rint(b.astype(np.int64)*m/512).astype(np.int64)
    require(np.all((-1024 <= q) & (q <= 1023)), "column overflow")
    require(np.all((-(1<<31) <= bias) & (bias < 1<<31)), "bias overflow")
    return q<<5, bias


def decode(y, row):
    require(y.shape == (99, 256) and row.shape == (256,), "result shape")
    return y.astype(np.float64)/(2*(512-row.astype(np.int64)))


def matrix(x, w, b, profile, row):
    require(profile["shifts"][1] == 5, "W11 required")
    wc, bc = rescale(w, b, row)
    px, pw, pb, acc = frame(x, wc, bc, profile)[:4]
    y, sat = encode14(acc)
    return dict(x=px, w=pw, b=pb, y=pack14(y)), decode(y,row), sat


def prepare(dest):
    dest.mkdir(parents=True)
    table = fit()
    with (dest/"scales.npy").open("xb") as f:
        np.save(f, table, allow_pickle=False)
    profiles = load_profiles(11)
    tests = json.loads((ROOT/"analysis/stream24/results/accuracy.json").read_bytes())["validation_tasks"]
    raw = REF/"raw"
    with np.load(REF/"stream24_inputs.npz", allow_pickle=False) as z:
        audio = z["x_f11"].astype(np.int64)
    for name in ("audio", "worst", "base"):
        target = dest/name
        target.mkdir()
        count = 0
        for i,row in enumerate(table):
            w,b = parameters(i)
            if name == "audio":
                x = audio[i]
            else:
                folder = raw/"real_speech/worst" if name == "worst" else raw
                stem = f"layer{i:02d}_"
                x = load_hex(folder/(stem+"x.hex"), "<i2").reshape(99,64)
                require(np.array_equal(w, load_hex(folder/(stem+"w.hex"), "<i2").reshape(64,256)), i)
                require(np.array_equal(b, load_hex(folder/(stem+"b.hex"), "<i4")), i)
            payload, _, clipped = matrix(x,w,b,profiles[i],row)
            require(not clipped, (name, i, clipped))
            checks = write_sample(target,i,payload)
            if name == "audio":
                require(checks["x"] == tests[i]["sha256"]["x"], i)
            count += int(payload["x"][::1024].sum()+36+payload["w"][::256].sum()+128+256)
        print("SCALE_INPUTS", name, count, sha(dest/"scales.npy"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    run = parser.add_subparsers(dest="command", required=True)
    build = run.add_parser("prepare")
    build.add_argument("dest", type=Path)
    read = run.add_parser("decode")
    read.add_argument("scales", type=Path)
    read.add_argument("layer", type=int, choices=range(12))
    read.add_argument("hex", type=Path)
    read.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.dest)
    else:
        values = unpack14(load_hex(args.hex,"<u4"))
        result = decode(values,load(args.scales)[args.layer])
        with args.output.open("xb") as f:
            np.save(f,result,allow_pickle=False)
