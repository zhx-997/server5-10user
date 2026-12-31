import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/"soc/stream24"))
from vectors import from_operands, require, sha, write_sample
from weights import load_profiles


def relative_error(values, target):
    return float(np.linalg.norm(values-target)/np.linalg.norm(target))


def load_hex(project, name, width):
    path = project/"verification/vectors"/(name+".hex")
    words = np.loadtxt(path, dtype=np.int64, converters={0:lambda v:int(v,16)})
    return words.reshape(14, width)


def tile_order(values):
    # Each 16-column group retires all 99 rows before advancing.
    return values.reshape(99, 16, 16).transpose(1, 0, 2).ravel()


def prepare(project, dest):
    manifest = json.loads((project/"SOURCE_SHA256.json").read_bytes())
    require(len(manifest) == 123 and all(sha(project/k) == v for k,v in manifest.items()), "30248 release files")
    sys.path.insert(0, str(project/"experiments/shared_bus_write_allocate_20261111"))
    from numeric_reference_native51 import frozen_configs, reference_task
    frozen_configs()
    packets = load_hex(project, "source", 8168)
    expected = load_hex(project, "matrix", 9504)
    raw = load_hex(project, "raw", 25344)
    codes = load_hex(project, "codes", 25344)
    profiles = load_profiles(11)
    rows = []
    dest.mkdir(parents=True, exist_ok=False)
    with np.load(project/"artifacts/reference/weights.npz", allow_pickle=False) as params:
        for i in range(12):
            case = project/f"examples/layer_{i:02d}_input.npy"
            x = np.load(case, allow_pickle=False)
            w, b = params[f"w{i:02d}"], params[f"b{i:02d}"]
            with np.load(ROOT/f"reference/raw/weights/layer{i:02d}.npz", allow_pickle=False) as ours:
                require(np.array_equal(w, ours["w_float"]) and np.array_equal(b, ours["b_float"]), i)
            reference = x.astype(np.float64) @ w.astype(np.float64) + b.astype(np.float64)
            other = reference_task(x, i)
            require(np.array_equal(other["source_words"], packets[i]), ("source", i))
            require(np.array_equal(tile_order(other["raw"]) & ((1<<33)-1), raw[i]), ("raw", i))
            require(np.array_equal(tile_order(other["codes"]) & 16383, codes[i]), ("code", i))
            require(np.array_equal(other["matrix_words"], expected[i]), ("result", i))
            vectors, result, clipped, _ = from_operands(x,w,b,profiles[i])
            hashes = write_sample(dest, i, vectors)
            rows.append(dict(layer=i, float_input_sha256=sha(case),
                             peer_nrmse=relative_error(other["decoded"], reference),
                             stream_nrmse=relative_error(result.astype(np.float64)/1024, reference),
                             stream_clipped=int(clipped), stream_sha256=hashes))
    require(all(max(r["peer_nrmse"], r["stream_nrmse"]) < .03 for r in rows), "precision")
    with (dest/"samples.json").open("x", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, allow_nan=False)
        f.write("\n")
    print("FINALS_INPUTS", len(manifest), len(rows), "max NRMSE",
          max(r["peer_nrmse"] for r in rows), max(r["stream_nrmse"] for r in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("project", type=Path)
    cli.add_argument("dest", type=Path)
    args = cli.parse_args()
    prepare(args.project.resolve(strict=True), args.dest)
