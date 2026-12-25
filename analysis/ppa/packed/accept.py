"""Keep timing/area gates separate from exploratory power propagation."""
import json
from pathlib import Path
import sys

metrics = json.loads(Path(sys.argv[1]).read_text())
for block in ("kwt_system_ingress", "kwt_shared_sram", "kwt_nice_core"):
    m = metrics[block]
    for kind in ("min", "max"):
        if m[f"slack_{kind}_ns"] < 0 or m[f"tns_{kind}_ns"] != 0:
            raise SystemExit(f"{block}: failed {kind} timing")
    if m["slew_or_load_violations"] or m["setup_diagnostics"]:
        raise SystemExit(f"{block}: electrical or setup diagnostics")
    if m["propagation_warning"]:
        print(f"{block}: power diagnostic only (STA-2402)")
area = metrics["core_plus_ingress_mm2"]
if not 0 < area < 0.971405:
    raise SystemExit("No improvement over archived P8.3")
print(f"PACKED_AREA {area:.6f} mm2, {(1-area/0.971405)*100:.2f}% below P8.3")
