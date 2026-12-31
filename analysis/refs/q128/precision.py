import argparse
import json
from pathlib import Path
import sys

import numpy as np

from operands import root, operands, require, encode, load_hex, load_profiles
from vectors import sha, unpack14
from column_scales import load, decode, rescale

sys.path.insert(0, str(root/"analysis/refs"))
sys.path.insert(0, str(root/"docs/stream72/animation"))
from continue_kwt import load_model
from mgpr_audio import audio, capture, error


def main():
    p = argparse.ArgumentParser()
    p.add_argument("case", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("vectors", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--weight-bits", type=int, choices=(11,12))
    p.add_argument("--scales", type=Path)
    args = p.parse_args()
    if args.scales and args.weight_bits != 11:
        p.error("column scales require W11")
    table = load(args.scales) if args.scales else None
    model = load_model()
    source = args.case/"audio_samples.json"
    inputs = json.loads(source.read_bytes())
    profiles = load_profiles(args.weight_bits)
    validation = set((args.data/"validation_list.txt").read_text().splitlines())
    testing = set((args.data/"testing_list.txt").read_text().splitlines())
    require(len(inputs) == 12 and not validation.intersection(testing), "dataset")
    rows = []
    for i, item in enumerate(inputs):
        rel = item["audio"]
        require(item["layer"] == i and (rel == "silence" or rel in validation), item)
        wav = audio(args.data, dict(class_id=int(rel != "silence"), path=rel))
        x, w, b, ref = capture(model, wav, i)
        x16, w16, b32, y16 = operands(args.case, i)
        require(np.array_equal(w16, encode(w,16,16)[0]) and np.array_equal(b32,encode(b,32,27)[0]),
                (i, "model"))
        difference = encode(x,16,11)[0]-x16
        print("Q128_INPUT", i, int(np.count_nonzero(difference)), int(np.abs(difference).max()), flush=True)
        words = load_hex(args.vectors/f"layer{i:02d}_y.hex", "<u4")
        ours = unpack14(words)
        # Independently recalculate the two FC1s using the actual integer
        # input from the published vector, without the transport coding.
        sx, sw, _ = profiles[i]["shifts"]
        def align(values, shift):
            unit = 1 << shift
            return np.clip((values+unit//2)//unit, -32768//unit, 32767//unit)*unit
        if table is not None:
            wc,bc = rescale(w16, b32, table[i])
            interpreted = decode(ours,table[i])
        else:
            wc,bc = w16,b32
            interpreted = ours/1024.
        acc = align(x16,sx) @ align(wc,sw)+bc
        reconstructed = np.clip(np.rint(acc/131072.), -8192,8191)
        require(np.array_equal(ours, reconstructed), (i, "rounding"))
        exact = (x16 @ w16 + b32)/float(2**27)
        rows.append(dict(layer=i, different_inputs=int(np.count_nonzero(difference)),
                         max_input_code_difference=int(np.abs(difference).max()),
                         stream_nrmse=error(interpreted, ref), q128_nrmse=error(y16/4096., ref),
                         stream_error_to_common_fixed=error(interpreted, exact),
                         q128_error_to_common_fixed=error(y16/4096., exact)))
    stats = dict(audio_list_sha256=sha(source), sample_count=12, weight_bits=args.weight_bits,
                 layers=rows, changed_x=sum(r["different_inputs"] for r in rows),
                 stream_max=max(r["stream_nrmse"] for r in rows), q128_max=max(r["q128_nrmse"] for r in rows))
    if args.scales:
        stats["scales_sha256"] = sha(args.scales)
    with args.destination.open("x") as f:
        json.dump(stats, f, indent=2, allow_nan=False)
        f.write("\n")
    print("Q128_ERRORS", stats["changed_x"], stats["stream_max"], stats["q128_max"])


if __name__ == "__main__":
    main()
