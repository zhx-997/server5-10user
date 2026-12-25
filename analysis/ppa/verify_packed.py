"""Recheck P8.3 vs packed SRAM from the published excerpts (standard library only)."""
from decimal import Decimal as D
from pathlib import Path
from runpy import run_path
import re
import sys

HERE = Path(__file__).resolve().parent
FC1 = HERE.parent / "fc1"
parse = run_path(str(FC1 / "compare.py"))["parse"]
# ORFS f18d8364, Nangate45. Unit values from the macro Liberty files.
# Optional argument: re-read and cross-check the four files from that checkout.
CELLS = {
    "1024x32": ("16406.082", "797666.000"),
    "128x32": ("3295.740", "173516.000"),
    "64x32": ("1240.624", "81627.200"),
    "128x64": ("5479.600", "303495.000"),
}
OLD = {"1024x32": 8, "128x32": 64}
NEW = {"1024x32": 4, "64x32": 16, "128x64": 8}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def one(pattern, source):
    hits = re.findall(pattern, source, re.M)
    require(len(hits) == 1, f"Expected one match for {pattern}, got {len(hits)}")
    return hits[0]


def check_lib(folder):
    for shape, values in CELLS.items():
        text = (folder / f"fakeram45_{shape}.lib").read_text()
        require(re.search(r'leakage_power_unit\s*:\s*"1nw"', text, re.I), shape)
        for field, expected in zip(("area", "cell_leakage_power"), values):
            actual = one(rf"^\s*{field}\s*:\s*([\d.]+)\s*;", text)
            require(D(actual) == D(expected), f"{shape} {field} changed")


def inspect(log, counts):
    text = (HERE / "reports" / log).read_text(encoding="utf8")
    area = D(0)
    for block, pins in (("kwt_nice_core",134), ("kwt_system_ingress",178), ("kwt_shared_sram",72)):
        body = one(rf"(?s)^PPA_BEGIN {block}\n(.*?)^PPA_END {block}$", text)
        summary = one(rf"(?s)^PPA_REPORT {block}\n(.*?)^END_REPORT$", body)
        for kind in ("max", "min"):
            require(D(one(rf"^worst slack {kind} (\S+)", summary)) >= 0, f"{block} slack")
            require(D(one(rf"^tns {kind} (\S+)", summary)) == 0, f"{block} TNS")
        for name in ("CHECK_SETUP_LINES", "ELECTRICAL_ISSUES"):
            require(one(rf"^{name} (\d+)", body) == "0", f"{block} {name}")
        require(one(r"^ACTIVITY_PINS (\d+) / (\d+)", summary) == (str(pins), str(pins)), block)
        if block != "kwt_shared_sram":
            area += D(one(r"^Design area ([\d.]+) um\^2", summary))
        if block != "kwt_nice_core":
            continue
        observed = {(s, int(n)) for s, n in re.findall(r"^\s*fakeram45_(\d+x\d+)\s+(\d+)$", body, re.M)}
        require(observed == set(counts.items()), f"Unexpected macros {observed}")
        macro_area = sum(D(CELLS[s][0]) * n for s,n in counts.items())
        leakage = sum(D(CELLS[s][1]) * n for s,n in counts.items()) / D(10**6)
        sta_leakage = D(one(r"^Macro\s+\S+\s+\S+\s+(\S+)", summary)) * 1000
        require(abs(leakage - sta_leakage) < D("0.00001"), "macro leakage mismatch")
        print(f"{log}: {sum(counts.values())} SRAMs, {macro_area} um^2, {leakage} mW leakage")
        if "STA-2402" in summary:
            print("  STA-2402: exclude propagated total power from improvement claims")
    return area / D(10**6)


def main():
    if len(sys.argv) > 1:
        check_lib(Path(sys.argv[1]))
    ref = parse(FC1 / "p83.log")
    packed = parse(FC1 / "packed.log")
    require(ref == packed, "per-layer cycles, reads or cumulative loads changed")
    cycles = sum(sum(row[0]) for row in packed.values())
    require(cycles == 3181541, "unexpected cycle count")
    print(f"24 tasks, 304128 words, {cycles} cycles, {24*150e6/cycles:.2f} tasks/s")
    before = inspect("p83.log", OLD)
    after = inspect("packed.log", NEW)
    require(before == D("0.971405") and 0 < after < before, "area regression")
    print(f"NICE + ingress: {before} -> {after} mm^2 (-{100*(1-after/before):.2f}%)")


if __name__ == "__main__":
    main()
