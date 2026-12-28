import argparse
import sys
from pathlib import Path

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("mgpr", type=Path)
parser.add_argument("dest", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.mgpr.resolve() / "numeric"))
from convert import convert

raw = Path(__file__).resolve().parents[2] / "reference/raw"
for name, source in (("worst", raw / "real_speech/worst"), ("base", raw)):
    for layer in range(12):
        prefix = f"layer{layer:02}"
        folder = args.dest / name / prefix
        folder.mkdir(exist_ok=True, parents=True)
        # Restore X at the repository's original F11 input precision.
        x = np.loadtxt(source / (prefix + "_x.hex"), dtype="<u4",
                       converters=lambda field: int(field, 16)).view("<i2").reshape(99, 64)
        with np.load(raw / "weights" / (prefix + ".npz"), allow_pickle=False) as w:
            np.savez(folder / "fc1.npz", input=x.astype(np.float64) / 2048,
                     weight=w["w_float"], bias=w["b_float"])
        convert(folder / "fc1.npz", folder, layer)
        length = int((folder / "count.hex").read_text(), 16)
        if not 0 < length <= 11680:
            raise ValueError((name, layer, length))
        print(f"MGPR_IMAGE suite={name} layer={layer} words={length}")
