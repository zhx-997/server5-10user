import argparse
import json
from pathlib import Path
import numpy as np

from vectors import ROOT, from_operands, require, sha, write_sample, encode14, pack14
from streams43 import frame
from precision_metrics import nrmse_from_sums


def load_profiles(weight_bits):
    profiles = json.loads((ROOT/"reference/py/profile42.json").read_bytes())["profiles"]
    if weight_bits is not None:
        require(weight_bits in (11, 12), "unsupported weight precision")
        for profile in profiles:
            profile["shifts"][1] = 16-weight_bits
    return profiles


def load_hex(path, dtype):
    return np.loadtxt(path, dtype="<u4", converters={0: lambda s: int(s, 16)}).view(dtype)


def make_sets(out, profiles, recorded):
    raw = ROOT/"reference/raw"
    manifest = json.loads((ROOT/"reference/py/vector_manifest.json").read_bytes())
    inputs = json.loads((ROOT/"reference/py/stream_manifest.json").read_bytes())
    speech = json.loads((ROOT/"analysis/stream72/accuracy.json").read_bytes())["validation_tasks"]
    for suite in (("worst", "base", "audio") if recorded else ("worst", "base")):
        dest = out/suite
        dest.mkdir(parents=True)
        count, scores = 0, []
        for layer, profile in enumerate(profiles):
            stem = f"layer{layer:02d}"
            if suite == "audio":
                with np.load(recorded/stem/"fc1.npz", allow_pickle=False) as data:
                    x, w, b = data["input"], data["weight"], data["bias"]
                with np.load(raw/"weights"/(stem+".npz"), allow_pickle=False) as ckpt:
                    require(np.array_equal(ckpt["w_float"], w) and np.array_equal(ckpt["b_float"], b),
                            "recorded weights")
                packed, y, sat, _ = from_operands(x, w, b, profile)
                reference = (x@w+b).astype(np.float64)
                scores.append(nrmse_from_sums(np.sum((y/1024.-reference)**2),
                                               np.sum(reference**2), reference.size))
                require(sat == 0 and scores[-1] < 0.03, layer)
                expected_x = speech[layer]["sha256"]["x"]
            else:
                src = raw if suite == "base" else raw/"real_speech"/suite
                files = [src/(stem+"_"+k+".hex") for k in ("x", "w", "b")]
                for path in files:
                    require(sha(path) == manifest[path.relative_to(raw).as_posix()], path)
                x = load_hex(files[0], "<i2").reshape(99,64)
                w = load_hex(files[1], "<i2").reshape(64,256)
                b = load_hex(files[2], "<i4")
                px, pw, pb, acc = frame(x, w, b, profile)[:4]
                y, _ = encode14(acc)
                packed = dict(x=px, w=pw, b=pb, y=pack14(y))
                expected_x = inputs[f"streams/{suite}/{stem}_x.hex"]
            hashes = write_sample(dest, layer, packed)
            require(hashes["x"] == expected_x, (suite, layer, "activation changed"))
            count += int(packed["x"][::1024].sum()+36+packed["w"][::256].sum()+128+256)
        print(suite, "payload", count, "words", "max NRMSE" if scores else "", max(scores) if scores else "")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--weight-bits", required=True, type=int, choices=(11,12))
    p.add_argument("--recorded", type=Path)
    args = p.parse_args()
    make_sets(args.out, load_profiles(args.weight_bits), args.recorded)
