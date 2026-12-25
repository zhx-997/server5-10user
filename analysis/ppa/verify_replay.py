"""Recompute FC1 task energy from the committed gate-run excerpts. Python 3."""
import argparse
import json
from math import isclose, isfinite
from pathlib import Path
import re

from verify_packed import FC1, HERE, one, parse, require

NICE, INGRESS, SHARED = "kwt_nice_core", "kwt_system_ingress", "kwt_shared_sram"
REPORT = HERE / "reports" / "replay.log"
MHZ = 150
TASKS = 24


def inspect(variant, top, body, cycles, reads):
    # Cross-check the repaired area and the pin population independently,
    # using the earlier archive of input-only activity for the same design.
    old = (HERE / "reports" / (variant+".log")).read_text(encoding="utf8")
    old = one(rf"(?s)^PPA_REPORT {top}\n(.*?)^END_REPORT$", old)
    inputs = int(one(r"^input +(\d+)$", old))
    population = inputs + int(one(r"^unannotated +(\d+)$", old))
    area = int(one(r"^Design area (\d+) um\^2", old))
    require(one(r"^REPLAY_PASS (.*)$", body) == f"{top} tasks={TASKS} cycles={cycles}", "window")
    if top == NICE:
        counts = one(r"^NICE requests=(\d+) reads=(\d+) writes=(\d+)$", body)
        require(tuple(map(int, counts)) == (TASKS, reads, TASKS*99*256//2), "NICE traffic")
    data = one(rf"^SAIF_CHECK {top} primary_inputs=(\d+) records=(\d+) clocks=(\d+) duration_fs=(\d+)$", body)
    pins, records, clocks, fs = map(int, data)
    require(pins == inputs and clocks > 0 and fs == round(cycles*10**9/MHZ), "SAIF units")
    annotated = int(one(r"^saif +(\d+)$", body))
    require(int(one(r"^unannotated +(\d+)$", body)) == 0 and
            annotated == population and records >= annotated, f"{top} coverage")
    require("Power (Watts)" in body and "STA-2402" not in body, "power report")
    result = json.loads(one(r"^GATE_RESULT (.+)$", body))
    require((result["variant"],result["top"],result["area_um2"],result["pins"]) ==
            (variant,top,area,annotated), "mismatched report")
    require(int(one(r"^Design area (\d+) um\^2", body)) == area, "area")
    mw = [1000*float(v) for v in one(r"^Total +(\S+) +(\S+) +(\S+) +(\S+)", body)]
    require(all(isfinite(v) and v >= 0 for v in mw) and mw[-1] > 0 and
            isclose(sum(mw[:3]), mw[-1], rel_tol=1e-6), "power split")
    for key, value in zip(("internal_mw","switching_mw","leakage_mw","total_mw"), mw):
        require(isclose(result[key], value, rel_tol=1e-7), key)
    macro = float(one(r"^Macro +\S+ +\S+ +(\S+)", body))
    previous = float(one(r"^Macro +\S+ +\S+ +(\S+)", old))
    require(isclose(macro, previous, rel_tol=1e-6), "macro leakage")
    uj = mw[-1]*cycles/(TASKS*MHZ*1000)
    require(isclose(result["energy_uj"], uj, rel_tol=1e-7), "energy units")
    print(f"{variant:6} {top:20} {annotated:8} pins  {mw[-1]:11.6f} mW  {uj:11.6f} uJ/task")
    return mw[-1]


def clock_terms(folder):
    """Unconditional macro clock internal energy, separate from leakage."""
    from verify_packed import OLD, NEW, CELLS, check_lib
    check_lib(folder)
    costs = {}
    for shape in CELLS:
        raw = (folder / f"fakeram45_{shape}.lib").read_text(encoding="utf8")
        for key, value in [("time_unit","1ns"),("current_unit","1uA"),("voltage_unit","1V")]:
            require(re.search(rf'\b{key}\s*:\s*"{value}"', raw), key)
        group = one(r"(?s)\bpin\s*\(\s*clk\s*\)\s*\{(.*?)\bbus\s*\(\s*rd_out\s*\)", raw)
        require(len(re.findall(r"\binternal_power\s*\(", group)) == 1 and
                not re.search(r"\bwhen\s*:",group), "clock pin model has changed")
        costs[shape] = sum(float(one(rf'\b{edge}_power\s*\(scalar\)\s*\{{\s*values\s*\("([\d.]+)"\)', group))
                           for edge in ("rise","fall"))
    for desc, counts in [("p83", OLD), ("packed", NEW), ("shared", {"1024x32":128})]:
        clock = sum(costs[k]*n for k,n in counts.items())*MHZ/1e6
        leak = sum(float(CELLS[k][1])*n for k,n in counts.items())/1e6
        print(f"{desc} macros: clock pin {clock:.7f} mW, leakage {leak:.7f} mW")


def main(path):
    metrics = parse(FC1 / "packed.log")
    require(metrics == parse(FC1 / "p83.log"), "different RTL tasks")
    cycles = sum(sum(m[0]) for m in metrics.values())
    reads = sum(m[1] for m in metrics.values())
    require(cycles == 3181541 and reads == 161710, "unexpected workload")
    text = path.read_text(encoding="utf8")
    rows = re.findall(r"^BEGIN (\w+) (\w+)\n(.*?)^END$", text, re.S | re.M)
    expected = {("p83", t) for t in (NICE, INGRESS, SHARED)} | {("packed", NICE)}
    require(len(rows) == 4 and {(v,t) for v,t,_ in rows} == expected, "missing or duplicate block")
    power = {(v,t):inspect(v,t,b,cycles,reads) for v,t,b in rows}
    print(f"{TASKS} tasks, {cycles} cycles, {cycles/(TASKS*MHZ):.6f} us/task")
    common = 0.0
    for label, extra in [("NICE",None), ("NICE + ingress",INGRESS), ("All three blocks",SHARED)]:
        if extra:
            common += power["p83", extra]
        a,b = [power[v,NICE]+common for v in ("p83","packed")]
        print(f"{label}: {a:.6f} -> {b:.6f} mW, "
              f"{a*cycles/(TASKS*MHZ*1000):.6f} -> {b*cycles/(TASKS*MHZ*1000):.6f} uJ/task, "
              f"{100*(b/a-1):+.3f}%")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", nargs="?", type=Path, default=REPORT)
    cli.add_argument("--lib", type=Path, help="Nangate45 lib directory for a separate clock/leakage check")
    args = cli.parse_args()
    main(args.report)
    if args.lib:
        clock_terms(args.lib)
