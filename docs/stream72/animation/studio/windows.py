import argparse
import csv
import hashlib
from pathlib import Path
import sys

import klayout.db as db

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from geometry import GDS_HASH, cutout, die_box


def extract(gds, folder, signals):
    with gds.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != GDS_HASH:
            raise ValueError("Expected the archived routed GDS")
    layout = db.Layout()
    layout.read(str(gds))
    top = layout.top_cell()
    if top.name != "kwt_e203_soc_top":
        raise ValueError(top.name)
    bridge, = (i for i in top.each_inst() if i.cell.name == "fc1_bridge")
    if bridge.dcplx_trans.angle != 0 or bridge.dcplx_trans.is_mirror():
        raise ValueError("Expected an unrotated bridge")
    bx, by, _, _ = die_box(bridge)
    with (folder / "pins.tsv").open(newline="") as f:
        rows = {row["pin"]:row for row in csv.DictReader(f, delimiter="\t")}
    for name in signals:
        pin = rows[name]
        metal = int(pin["metal"])
        center = (bx + float(pin["x"]), by + float(pin["y"]))
        if metal not in (5, 6):
            raise ValueError((name, metal))
        cutout(layout, top, center, 11 + 2 * (metal - 1), folder / f"{name}.npz")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reconstruct local routing at the FC1 interface pins.")
    parser.add_argument("gds", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("signals", nargs="+")
    args = parser.parse_args()
    extract(args.gds, args.folder, args.signals)
