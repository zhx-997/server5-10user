"""Recompute published benchmark values from existing measurements (Python 3.8+)."""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "v4.3" / "results"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(name):
    return json.loads((RESULTS / (name + ".json")).read_bytes())


def total(rows):
    require([row["layer"] for row in rows] == list(range(12)), "layer order/count")
    require(all(row["cycles"] > 0 for row in rows), "invalid cycle count")
    return sum(row["cycles"] for row in rows)


def main(log):
    old = read("paired_v42")
    new = read("functional")
    vcs = read("extra")["tb_kwt_public_sram"]
    a, b = total(old["cycles"]), total(vcs)
    require(new["passed"] and new["matrices"][:12] == vcs, "XSim/VCS mismatch")
    require(a == old["total_cycles"] == 712077 and b == new["total_12_cycles"] == 193356,
            "paired cycle counts")
    print(f"Core: {a} -> {b} cycles, {a / b:.3f}x throughput at equal clock")
    print(f"At 150 MHz: {12 * 150e6 / a:.2f} -> {12 * 150e6 / b:.2f} Dense1 tasks/s")

    ppa = read("ppa")
    points = ppa["points"]
    corners = {(p["corner"], round(1000 / p["period_ns"])) for p in points}
    require(len(points) == 8 and corners == {(c, f) for c in ("ss", "ff")
                                           for f in (150, 160, 170, 180)}, "sweep")
    require(all(p["timing_pass"] and not p["reported_violations"]
                and min(p["setup_hold_ns"]) >= 0 for p in points), "timing checks")
    print(f"Core area: {ppa['v42_reference_area']/1e6:.6f} -> {ppa['v43_area']/1e6:.6f} mm2")
    print("Timing: SS and FF, 150/160/170/180 MHz, 8/8 points passed")

    gates = [g for g in read("gate") if g["version"] == "v43" and g["layer"] == 0]
    require({g["corner"] for g in gates} == {"ss", "ff"}
            and all(g["passed"] and g["cycles"] == vcs[0]["cycles"] for g in gates),
            "layer 0 SDF")
    power = read("power_summary")["measurements"]
    require([p["version"] for p in power] == ["v42", "v43"], "power versions")
    for p, ref in zip(power, [old["cycles"][0], vcs[0]]):
        require(p["corner"] == "ss" and p["clock_MHz"] == 150
                and p["cycles"] == ref["cycles"], "power window")
        require(math.isclose(p["power_mW"] * p["duration_us"] / 1000,
                             p["energy_uJ"], rel_tol=1e-6), "energy units")
    e0, e1 = (p["energy_uJ"] for p in power)
    print(f"Layer 0 SS: {e0:.3f} -> {e1:.3f} uJ, {1-e1/e0:.2%} less energy")

    acc = read("accuracy")
    require(acc["samples"] == 600 and len(acc["layers"]) == 12, "validation set")
    worst = max(row[1] for row in acc["layers"])
    require(math.isclose(worst, acc["max_layer_nrmse"]), "NRMSE")
    print(f"600 samples, 12 Dense1 layers: worst aggregate layer NRMSE {worst:.5%}")

    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    require(sum(s.startswith("SOC_BOOT_PASS ") for s in lines) == 2, "boot count")
    require("SOC_EXECUTION_ALL_PASS tasks=12 checked_words=58547 boots=2" in lines,
            "missing SoC pass marker")
    rows = [{k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", s)}
            for s in lines if s.startswith("SOC_TASK_PERFORMANCE ")]
    require([r["layer"] for r in rows] == list(range(12)), "P7 layer sequence")
    require(all(0 < r["nice_cycles"] <= r["workload_cycles"] for r in rows),
            "P7 timing window")
    require([r["checked_words"] for r in rows] == [r["writes"] for r in vcs],
            "P7 checked output length differs from the core for at least one layer")
    words = sum(r["checked_words"] for r in rows)
    cycles = sum(r["workload_cycles"] for r in rows)
    require((words, cycles) == (58547, 1457604), "P7 totals")
    print(f"P7 RTL: 2 boots, {words} checked words, {cycles} workload cycles")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "p7_soc_excerpt.txt")
