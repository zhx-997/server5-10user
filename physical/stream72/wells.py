import argparse
from pathlib import Path

import klayout.db as db

parser = argparse.ArgumentParser()
parser.add_argument("gds", type=Path)
a = parser.parse_args()
layout = db.Layout()
layout.read(str(a.gds))
top = layout.top_cell()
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
    print(f"{depth} top={top.name} well4={rule.size()} width={u.width_check(limit).size()} "
          f"notch={u.notch_check(limit).size()} overlap={(n & p).size()} area={u.area()}", flush=True)
