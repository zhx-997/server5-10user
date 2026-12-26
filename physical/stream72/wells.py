import argparse
import hashlib
import json
from pathlib import Path

import klayout.db as db

parser = argparse.ArgumentParser()
parser.add_argument("gds", type=Path)
parser.add_argument("--report", type=Path)
a = parser.parse_args()
layout = db.Layout()
layout.read(str(a.gds))
top = layout.top_cell()
result = {}
for depth in ["flat", "deep", "intact"]:
    store = db.DeepShapeStore()
    store.threads = 2
    if depth == "intact":
        store.max_vertex_count = 4096
        store.max_area_ratio = 0
    args = [store, db.ICplxTrans(1.0)] if depth != "flat" else [db.ICplxTrans(1.0)]
    n = db.Region(top.begin_shapes_rec(layout.layer(3, 0)), *args)
    p = db.Region(top.begin_shapes_rec(layout.layer(2, 0)), *args)
    u = n | p
    limit = round(0.2/layout.dbu)
    rule = u.separation_check(u, limit)
    numbers = dict(well4=rule.size(), width=u.width_check(limit).size(),
                   notch=u.notch_check(limit).size(), overlap=(n & p).size(), area=u.area())
    result[depth] = numbers
    print(depth, f"top={top.name}", *(f"{k}={v}" for k, v in numbers.items()), flush=True)
if len({entry["area"] for entry in result.values()}) != 1 or result["flat"]["area"] <= 0:
    raise ValueError("Inconsistent well area")
for mode, counts in result.items():
    if any(counts[k] for k in ("width", "notch", "overlap")) or (mode != "deep" and counts["well4"]):
        raise ValueError((mode, counts))
if a.report:
    with a.gds.open("rb") as src:
        fingerprint = hashlib.file_digest(src, "sha256").hexdigest()
    with a.report.open("x", encoding="utf-8") as dest:
        json.dump(dict(top=top.name, gds_sha256=fingerprint, dbu_um=layout.dbu,
                       threshold_um=limit*layout.dbu, checks=result), dest, indent=2)
        dest.write("\n")
