import argparse
import hashlib
import json
import math
from pathlib import Path

import klayout.db as db


def inspect(gds):
    layout = db.Layout()
    layout.read(str(gds))
    # MANUFACTURINGGRID 0.0050 in NangateOpenCellLibrary.tech.lef, in um.
    grid = round(0.005 / layout.dbu)
    if grid < 1 or not math.isclose(grid*layout.dbu, 0.005):
        raise ValueError("GDS database units cannot express the 5 nm grid")
    layers = [i for i in layout.layer_indexes()
              if 1 <= layout.get_info(i).layer <= 29 and layout.get_info(i).datatype == 0]
    counts = {layout.get_info(i).layer: 0 for i in layers}
    cells = instances = 0
    for cell in layout.each_cell():
        cells += 1
        # Orthogonal transforms map the grid onto itself if their
        # displacement and both array pitch vectors lie on the grid.
        for inst in cell.each_inst():
            if inst.is_complex():
                raise ValueError((cell.name, inst.cplx_trans))
            delta = inst.trans.disp
            if delta.x % grid or delta.y % grid:
                raise ValueError((cell.name, inst.cell.name, delta))
            if inst.is_regular_array():
                if any(v.x % grid or v.y % grid for v in (inst.a, inst.b)):
                    raise ValueError((cell.name, inst.a, inst.b))
                instances += inst.na * inst.nb
            else:
                instances += 1
        for idx in layers:
            raw = db.Region(cell.shapes(idx))
            raw.merged_semantics = False
            if raw.is_empty():
                continue
            layer = layout.get_info(idx).layer
            counts[layer] += raw.size()
            errors = raw.grid_check(grid, grid)
            if not errors.is_empty():
                raise ValueError((cell.name, layer, errors.size(), str(next(errors.each()))))
    if not instances or not all(counts.get(k, 0) for k in (1, 2, 3, 9, 10, 11, 13)):
        raise ValueError("Incomplete layout")
    with gds.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    extent = layout.top_cell().dbbox()
    abstract_rams = sorted(c.name for c in layout.each_cell()
                           if c.name.startswith("fakeram") and c.is_empty())
    return dict(top=layout.top_cell().name, gds_sha256=sha, dbu_um=layout.dbu, grid_nm=5,
                width_um=extent.width(), height_um=extent.height(), abstract_rams=abstract_rams,
                cell_definitions=cells, instances_in_definitions=instances,
                polygons_per_layer=counts, off_grid_vertices=0, off_grid_transforms=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("gds", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    a = parser.parse_args()
    result = inspect(a.gds)
    with a.report.open("x") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")
    print("GRID_PASS", result["top"], result["instances_in_definitions"],
          sum(result["polygons_per_layer"].values()))
