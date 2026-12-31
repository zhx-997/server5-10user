import argparse
import json
from pathlib import Path

import numpy as np

from vectors import ROOT, encode14, pack14, require, sha, write_sample
from weights import load_profiles, make_sets
from numeric_model import encode
from streams43 import frame
from vector_io import pairs

REF = ROOT/"reference"
INPUTS = REF/"stream24_inputs.npz"


def archive(recorded):
    samples = []
    for layer in range(12):
        with np.load(recorded/f"layer{layer:02d}/fc1.npz", allow_pickle=False) as f:
            inputs, clipped = encode(f["input"], 16, 11)
        require(clipped == 0 and inputs.shape == (99,64), layer)
        samples.append(inputs.astype("<i2"))
    return np.stack(samples)


def prepare(dest, samples, weight_bits, bits):
    require(samples.shape == (12,99,64) and samples.dtype == np.dtype("<i2"), "FC1 operands")
    reference = json.loads((ROOT/"analysis/stream72/accuracy.json").read_bytes())["validation_tasks"]
    profiles = load_profiles(weight_bits)
    originals = load_profiles(None)
    dest.mkdir(parents=True, exist_ok=False)
    for i, x in enumerate(samples):
        with np.load(REF/"raw/weights"/f"layer{i:02d}.npz", allow_pickle=False) as data:
            w = encode(data["w_float"], 16, 16)[0]
            b = encode(data["b_float"], 32, 27)[0]
        px, pw, pb, acc, y16 = frame(x, w, b, profiles[i])[:5]
        values = pairs(y16) if bits == 16 else pack14(encode14(acc)[0])
        hashes = write_sample(dest, i, dict(x=px, w=pw, b=pb, y=values))
        expected = reference[i]["sha256"]
        require(hashes["x"] == expected["x"] and hashes["b"] == expected["b"], ("changed inputs", i))
        if profiles[i]["shifts"] == originals[i]["shifts"]:
            require(hashes["w"] == expected["w"], ("weight packing", i))
            if bits == 16:
                require(hashes == expected, ("F11 reference", i))
    print("REPLAY_INPUTS_PASS", len(samples), "Y", bits, "weight precision", weight_bits or "per layer")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--weight-bits", type=int, choices=(11,12))
    p.add_argument("--output-bits", type=int, choices=(14,16), default=14)
    p.add_argument("--archive-from", type=Path, help="floating FC1 matrices exported by mgpr_audio.py")
    p.add_argument("--accuracy", type=Path, help="check every input and reference output against a speech report")
    args = p.parse_args()
    if args.output_bits == 16 and args.weight_bits:
        p.error("F11 uses the original per-layer weights")
    if args.archive_from:
        samples = archive(args.archive_from)
    else:
        with np.load(INPUTS, allow_pickle=False) as data:
            require(data.files == ["x_f11"], "unexpected fields in input archive")
            samples = data["x_f11"]
    prepare(args.output/"audio", samples, args.weight_bits, args.output_bits)
    if args.accuracy:
        tasks = json.loads(args.accuracy.read_bytes())["validation_tasks"]
        require(len(tasks) == 12, "missing performance cases")
        for i, task in enumerate(tasks):
            require(task["layer"] == task["sample_id"] == i, "sample order")
            for key in ("x","w","b","y"):
                require(sha(args.output/"audio"/f"layer{i:02d}_{key}.hex") == task["sha256"][key], (i,key))
    if args.output_bits == 14:
        make_sets(args.output, load_profiles(args.weight_bits), None)
    if args.archive_from:
        with INPUTS.open("xb") as stream:
            np.savez_compressed(stream, x_f11=samples)


if __name__ == "__main__":
    main()
