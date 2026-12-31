import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "reference/py"))
from numeric_model import encode
from streams43 import frame
from vector_io import emit, pairs


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode14(acc):
    # Round the original F27 result once. The F11 halfwords cannot serve
    # as an intermediate value at the F10 rounding boundaries.
    value, saturated = encode(np.asarray(acc, dtype=np.float64) / 2**27, 14, 10)
    magnitude = np.abs(acc)
    quotient, residue = np.divmod(magnitude, 1 << 17)
    up = (residue > 65536) | ((residue == 65536) & (quotient % 2 == 1))
    exact = np.clip(np.sign(acc) * (quotient + up), -8192, 8191)
    require(np.array_equal(exact, value), "F10 rounding")
    return value, saturated


def pack14(values):
    values = np.asarray(values, dtype=np.int64)
    require(values.shape == (99, 256) and np.all((-8192 <= values) & (values <= 8191)),
            "signed 14-bit output range")
    bits = (values[..., None] >> np.arange(14)) & 1
    words = np.packbits(bits.astype(np.uint8), bitorder="little").view("<u4")
    require(words.size == 11088, "matrix length")
    require(np.array_equal(unpack14(words), values), "matrix field order")
    return words


def unpack14(words):
    data = np.asarray(words, dtype=np.int64).reshape(-1)
    require(data.size == 11088, "matrix length")
    offsets = np.arange(99*256, dtype=np.int64)*14
    slots, shift = np.divmod(offsets, 32)
    extended = np.append(data, 0)
    bits = (extended[slots] >> shift) | (extended[slots+1] << (32-shift))
    return (((bits & 16383) ^ 8192) - 8192).reshape(99, 256)


def from_operands(x, w, b, profile):
    encoded = [encode(arg, width, frac)[0] for arg, width, frac in
               ((x, 16, 11), (w, 16, 16), (b, 32, 27))]
    xx, ww, bb, acc, old = frame(*encoded, profile)[:5]
    result, saturated = encode14(acc)
    return {"x": xx, "w": ww, "b": bb, "y": pack14(result)}, result, saturated, pairs(old)


def write_sample(directory, layer, vectors):
    hashes = {}
    for key, words in vectors.items():
        path = directory / f"layer{layer:02d}_{key}.hex"
        emit(path, words)
        hashes[key] = sha(path)
    return hashes


def write_fixed(source, output):
    manifest = json.loads((ROOT / "reference/py/stream_manifest.json").read_bytes())
    for suite in ("worst", "base"):
        dest = output / suite
        dest.mkdir(parents=True, exist_ok=False)
        for layer in range(12):
            stem = f"layer{layer:02d}_"
            for key in ("x", "w", "b", "acc", "y"):
                path = source / suite / (stem+key+".hex")
                require(sha(path) == manifest[f"streams/{suite}/{path.name}"], path)
                if key in ("x", "w", "b"):
                    shutil.copyfile(path, dest / path.name)
            raw = np.loadtxt(source / suite / (stem+"acc.hex"), dtype=np.int64,
                             converters={0: lambda x: int(x, 16)})
            acc = ((raw ^ (1 << 39)) - (1 << 39)).reshape(99, 256)
            y, _ = encode14(acc)
            emit(dest / (stem+"y.hex"), pack14(y))
        print("FIXED14", suite, "12 tasks", flush=True)


def write_recorded(source, output):
    profiles = json.loads((ROOT / "reference/py/profile42.json").read_bytes())["profiles"]
    tasks = json.loads((ROOT / "analysis/stream72/accuracy.json").read_bytes())["validation_tasks"]
    dest = output / "audio"
    dest.mkdir(parents=True, exist_ok=False)
    for i, t in enumerate(tasks):
        with np.load(source / f"layer{i:02d}/fc1.npz", allow_pickle=False) as data:
            vectors, _, _, old = from_operands(data["input"], data["weight"], data["bias"], profiles[i])
        hashes = write_sample(dest, i, vectors)
        require(all(hashes[k] == t["sha256"][k] for k in ("x", "w", "b")), i)
        require(np.array_equal(old, np.loadtxt(source / f"layer{i:02d}/stream72_y.hex",
                dtype=np.int64, converters={0: lambda x: int(x, 16)})), i)
    print("AUDIO14 12 tasks", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fixed", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--recorded", type=Path, help="per-layer floating operands from mgpr_audio.py")
    args = parser.parse_args()
    write_fixed(args.fixed, args.output)
    if args.recorded:
        write_recorded(args.recorded, args.output)
