import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import klayout.db as db


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def geometry(layout, cell, layer):
    return db.Region(cell.begin_shapes_rec(layout.layer(layer, 0)))


def check(library, gds):
    lib = db.Layout()
    lib.read(str(library))
    chip = db.Layout()
    chip.read(str(gds))
    if not math.isclose(chip.dbu, lib.dbu):
        raise ValueError("Database units differ")
    top = chip.top_cell()
    if top.name != "kwt_e203_soc_top":
        raise ValueError(top.name)
    counts = Counter()
    bridges = []
    for inst in top.each_inst():
        name = inst.cell.name
        if name.startswith("CLKGATE_"):
            counts[name] += inst.na*inst.nb if inst.is_regular_array() else 1
        if name == "fc1_bridge":
            bridges.append(inst)
    tile, = bridges
    if tile.is_complex() or tile.is_regular_array():
        raise ValueError("Expected one orthogonal FC1 instance")

    # Check the supplied library without editing the cell layouts.
    enclosure = round(0.005/lib.dbu)
    gates = {}
    for drive in (1, 2, 4, 8):
        name = f"CLKGATE_X{drive}"
        cell = lib.cell(name)
        active, poly, contact = [geometry(lib, cell, layer) for layer in (1, 9, 10)]
        if any(r.is_empty() for r in (active, poly, contact)):
            raise ValueError(name)
        markers = {"CONTACT.4": active.enclosing_check(contact, enclosure).size(),
                   "CONTACT.5": poly.enclosing_check(contact, enclosure).size()}
        gates[name] = dict(instances=counts[name], library_markers=markers)
        if counts[name]:
            for layer, original in zip((1, 9, 10), (active, poly, contact)):
                if not (geometry(chip, chip.cell(name), layer) ^ original).is_empty():
                    raise ValueError(("geometry differs", name, layer))
    if not counts or not set(counts) <= gates.keys():
        raise ValueError(counts)

    # A hierarchical report can list the same via pair in both cells.
    # In global coordinates it corresponds to one physical pair.
    spacing = round(0.160/chip.dbu)
    inner = geometry(chip, tile.cell, 18).transformed(tile.trans)
    merged = geometry(chip, top, 18)
    outer = merged - inner
    if inner.is_empty() or outer.is_empty():
        raise ValueError("Expected via4 cuts on both sides")
    via = dict(bridge=inner.space_check(spacing).size(), outside=outer.space_check(spacing).size(),
               across=outer.separation_check(inner, spacing).size(), merged=merged.space_check(spacing).size())
    if any(via.values()) or any(any(gates[k]["library_markers"].values()) for k in counts):
        raise ValueError((via, gates))
    return dict(top=top.name, library_sha256=digest(library), gds_sha256=digest(gds),
                contact_enclosure_nm=5, clock_gates=gates, via4_spacing_nm=160, via4_markers=via)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("library", type=Path)
    parser.add_argument("gds", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    a = parser.parse_args()
    data = check(a.library, a.gds)
    with a.report.open("x") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")
    print("BOUNDARY_PASS", data["via4_markers"], data["clock_gates"])
