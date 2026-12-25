"""Check the live mapped netlist, including the full Liberty area per macro."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import re
import sys


def report(counts, library):
    area = Decimal(0)
    bits = 0
    for shape, n in sorted(counts.items()):
        depth, width = map(int, shape.split("x"))
        bits += n * depth * width
        lib = (library / f"fakeram45_{shape}.lib").read_text()
        cells = re.findall(r"^\s*area\s*:\s*([\d.]+)\s*;", lib, re.M)
        if len(cells) != 1:
            raise ValueError(f"Expected one cell area for {shape}")
        area += n * Decimal(cells[0])
    print(f"LOCAL_SRAM {dict(counts)} macros={sum(counts.values())} "
          f"bytes={bits//8} area_um2={area}")
    return area


netlist = Path(sys.argv[1]).read_text()
library = Path(sys.argv[2])
found = Counter(re.findall(r"^\s*fakeram45_(\d+x\d+)\s+", netlist, re.M))
if found != {"1024x32": 4, "64x32": 16, "128x64": 8}:
    raise ValueError(f"Unexpected packed macro counts {found}")
old = report({"1024x32": 8, "128x32": 64}, library)
new = report(found, library)
print(f"LOCAL_SRAM delta_um2={new-old} reduction={100*(old-new)/old:.4f}%")
