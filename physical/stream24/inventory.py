import json
from collections import Counter
from pathlib import Path
import sys

soc = Path(sys.argv[1])
source = Path(sys.argv[2])
block = json.loads(source.read_bytes())["design"]
connected = json.loads((source.parent/"connected.json").read_bytes())["modules"]["\\fc1_bridge"]
mapped = json.loads((soc.parent/"area/bridge.json").read_bytes())["modules"]["\\kwt_e203_soc_top"]
for key in ("num_cells_by_type", "num_cells"):
    if connected[key] != mapped[key]:
        raise ValueError(f"Integrated inventory differs from the SoC: {key}")
if round(connected["area"],3) != round(mapped["area"],3):
    raise ValueError("Integrated standard-cell area differs from the SoC")
difference = Counter(block["num_cells_by_type"])
difference.subtract(connected["num_cells_by_type"])
if any(v < 0 for v in difference.values()) or any(k.startswith(("DFF","CLKGATE","fakeram"))
                                               for k in +difference):
    raise ValueError("State or memory changed while pruning unused outputs")
print("P_MASK_CONE", dict(+difference), "um2", round(block["area"]-connected["area"],3))
print("PHYSICAL_INVENTORY", block["num_cells"], round(block["area"], 3))

if len(sys.argv) == 4:
    outside = json.loads(Path(sys.argv[3]).read_bytes())["design"]
    total = json.loads((soc.parent/"area/full.json").read_bytes())["design"]
    platform = Counter(outside["num_cells_by_type"])
    if platform.pop("fc1_bridge") != 1:
        raise ValueError("Expected one accelerator")
    if platform + Counter(connected["num_cells_by_type"]) != total["num_cells_by_type"]:
        raise ValueError("Top-level cells differ from the mapped SoC")
    if round(outside["area"]+connected["area"],3) != round(total["area"],3):
        raise ValueError("Top-level area differs from the mapped SoC")
    print("CHIP_INVENTORY", total["num_cells"], round(total["area"], 3))
