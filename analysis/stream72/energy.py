import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from verify import here, require

clock_hz = 150_000_000


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def breakdown(report, q128):
    # Group by instance path. Platform includes any top-level cells
    # OpenROAD has inserted outside the original block hierarchies.
    totals = defaultdict(list)
    with report.open() as f:
        require("Internal" in next(f) and "(Watts)" in next(f) and next(f).startswith("---"), report)
        for data in csv.reader(f, delimiter=" ", skipinitialspace=True):
            name = data[4]
            if q128:
                key = ("cpu" if name.startswith("cpu/") else "shared" if name.startswith("bus/shared/")
                       else "accelerator" if name.startswith("bus/") else "platform")
            else:
                key = ("cpu" if "/u_e203_cpu_top/" in name else "shared" if name.startswith("u_shared_sram/")
                       else "accelerator" if "/u_stream/" in name else "platform")
            totals[key].append(math.fsum(float(x) for x in data[:3]))
    require({"cpu", "shared", "accelerator"} <= totals.keys(), report)
    return {k: math.fsum(v) for k,v in totals.items()}


def sum_instances(path, n, groups, memory, private_count=72, platform_count=256):
    # OpenSTA reduces individual cells and category totals separately in
    # single precision. Sum the exported leaf powers with compensation and
    # retain both discrepancies so they can be checked independently.
    columns = [[], [], [], []]
    names = set()
    matched_memories = 0
    with path.open() as f:
        require("Internal" in next(f) and "(Watts)" in next(f) and next(f).startswith("---"), path)
        for row in csv.reader(f, delimiter=" ", skipinitialspace=True):
            require(len(row) == 5 and row[4] not in names, row)
            names.add(row[4])
            values = tuple(map(float, row[:4]))
            require(all(math.isfinite(x) for x in values), row)
            require(math.isclose(math.fsum(values[:3]), values[3], rel_tol=4e-7, abs_tol=1e-18), row)
            if row[4] in memory:
                require(memory[row[4]] == values[3], row[4])
                matched_memories += 1
            for dest, value in zip(columns, values):
                dest.append(value)
    require((private_count, platform_count) in ((72, 256), (24, 256), (52, 160)), "macro organization")
    require(len(names) == n and matched_memories == len(memory) == platform_count+private_count, path)
    totals = [math.fsum(col) for col in columns]
    accurate = math.fsum(totals[:3])
    require(math.isclose(accurate, totals[3], rel_tol=4e-7) and accurate > 0, totals)
    raw = groups["Total"]
    grouped = [math.fsum(v[i] for k, v in groups.items() if k != "Total") for i in range(4)]
    # Worst-case absolute rounding bound for the native sequence of
    # n float additions, including cancellation in internal energy.
    u = 2.0**-24
    require(0 < (n+2)*u < 1, n)
    gamma = (n+2)*u / (1-(n+2)*u)
    for index in range(3):
        bound = gamma * math.fsum(map(abs, columns[index]))
        require(abs(raw[index]-totals[index]) <= bound, ("design", index))
        require(abs(grouped[index]-totals[index]) <= bound, ("power groups", index))
    return dict(count=n, components_W=totals[:3], watts=accurate,
                design_minus_leaf_W=raw[3]-accurate, groups_minus_leaf_W=grouped[3]-accurate)


def measure(folder, saif, log, entries, private_count=72):
    lines = log.read_text().splitlines()
    passed = [l for l in lines if l.startswith("STREAM_PASS ")]
    windows = [l for l in lines if l.startswith("FC1_SAIF ")]
    require(len(passed) == len(windows) == 1, log)
    require(not any("%Error" in l or "%Fatal" in l for l in lines), log)
    tasks = [dict(x.split("=") for x in l.split()[1:]) for l in lines if l.startswith("STREAM_TASK ")]
    require(tasks == [{k: v for k, v in r.items() if k != "suite"} for r in entries], "activity/functional mismatch")
    clocks = sum(int(r["cycles"]) for r in entries)
    require(len(tasks) == 12 and saif.stat().st_size > 0, saif)
    totals = dict(pair.split("=") for pair in passed[0].split()[1:])
    require(int(totals["tasks"]) == len(tasks) and int(totals["cycles"]) == clocks, totals)
    require(int(totals["words"]) == sum(int(row["words"]) for row in entries), totals)
    require(int(totals["load"]) == sum(int(row["load_end"]) for row in entries), totals)
    expect = {"tasks": 12, "cycles": clocks, "femtoseconds": clocks * 6666666}
    require({k: int(v) for k, v in (x.split("=") for x in windows[0].split()[1:])} == expect, windows)
    return report_power(folder, saif, clocks, len(tasks), private_count)


def report_power(folder, saif, clocks, count, private_count):
    require(count > 0 and clocks > 0 and saif.stat().st_size > 0, "invalid window")
    require(private_count in (24, 72), "unknown SRAM organization")
    diagnostics = (folder.parent/(folder.name+".power.log")).read_text()
    require("STA-2402" not in diagnostics and "[ERROR" not in diagnostics,
            "activity propagation or SAIF import failed")
    report = (folder/"total.rpt").read_text().splitlines()
    require(not any("warning" in l.lower() or "error" in l.lower() for l in report), "inspect power diagnostics")
    require(any("(Watts)" in l for l in report), "power units")
    groups = {}
    for line in report:
        row = line.split()
        if row and row[0] in ("Sequential", "Combinational", "Clock", "Macro", "Pad", "Total"):
            groups[row[0]] = list(map(float, row[1:5]))
    require(len(groups) == 6, "missing power category")
    for label, breakdown in groups.items():
        require(all(math.isfinite(n) and n >= 0 for n in breakdown), label)
        require(math.isclose(sum(breakdown[:3]), breakdown[3], rel_tol=2e-5, abs_tol=1e-10), label)
    counts = Counter()
    watts = defaultdict(float)
    seen = {}
    for line in (folder/"memories.rpt").read_text().splitlines()[3:]:
        internal, switching, leakage, value, name = line.split()
        require(name not in seen, name)
        seen[name] = float(value)
        require(float(value) > 0 and float(leakage) > 0, name)
        terms = list(map(float, (internal, switching, leakage)))
        require(all(math.isfinite(v) and v >= 0 for v in terms), name)
        require(math.isclose(sum(terms), float(value), rel_tol=2e-5), name)
        if "u_shared_sram/" in name:
            bank = "shared"
        elif "u_stream/" in name:
            bank = "private"
        elif "u_e203_itcm_ram/" in name:
            bank = "itcm"
        elif "u_e203_dtcm_ram/" in name:
            bank = "dtcm"
        else:
            raise ValueError(name)
        counts[bank] += 1
        watts[bank] += float(value)
    require(counts == dict(shared=128, private=private_count, itcm=64, dtcm=64), counts)
    require(math.isclose(sum(watts.values()), groups["Macro"][3], rel_tol=2e-5), "memory power")
    n, = [int(line.split()[1]) for line in diagnostics.splitlines() if line.startswith("POWER_INSTANCES ")]
    cells = sum_instances(folder/"instances.rpt", n, groups, seen, private_count)
    total = cells["watts"]
    coverage = dict((name, int(count)) for name, count in
                    (l.split() for l in (folder/"coverage.rpt").read_text().splitlines() if l.strip()))
    require(coverage["saif"] > 0 and coverage["unannotated"] >= 0, coverage)
    return dict(tasks=count, cycles=clocks, seconds=clocks/clock_hz,
                throughput=count*clock_hz/clocks,
                energy_uJ=1e6*total*clocks/(count*clock_hz), watts=total, power_by_group_W=groups,
                leaf_sum=cells, macro_counts=counts, memory_W=watts, pins=coverage,
                saif_sha256=digest(saif))


def estimate(results, soc, identity, records, private_count=72):
    require(identity["clock_MHz"] * 1e6 == clock_hz, "clock mismatch")
    require(digest(soc/"hierarchical.v") == identity["mapped_soc_sha256"], "wrong mapped design")
    db = digest(soc/"buffered.odb")
    require(db == identity["soc_buffered_sha256"]["buffered.odb"], "wrong timing database")
    with records.open(newline="") as f:
        gate = list(csv.DictReader(f))
    info = {"timing_database_sha256": db, "mapped_soc_sha256": identity["mapped_soc_sha256"],
            "write_ack": identity["write_ack"],
            "clock_Hz": clock_hz,
            "order": ["internal", "switching", "leakage", "total"], "suites": {}}
    for s in ("worst", "base", "audio"):
        result = measure(results/s, results/(s+".saif"), results/(s+".log"),
                         [r for r in gate if r["suite"] == s], private_count)
        require(result["cycles"] == identity["tasks"][s]["cycles"], s)
        info["suites"][s] = result
        print(s, result["cycles"], result["watts"], result["energy_uJ"], result["pins"])
    fixed = [info["suites"][s] for s in ("worst", "base")]
    cycles = sum(r["cycles"] for r in fixed)
    weighted = sum(r["watts"]*r["cycles"] for r in fixed)/cycles
    n = sum(r["tasks"] for r in fixed)
    require(n == 24 and all(r["pins"] == fixed[0]["pins"] for r in info["suites"].values()),
            "inconsistent activity coverage")
    info["fixed24"] = dict(tasks=n, cycles=cycles, watts=weighted,
                           energy_uJ=1e6*weighted*cycles/(n*clock_hz),
                           throughput=n*clock_hz/cycles)
    return info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("soc", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--implementation", type=Path, default=here/"implementation.json")
    parser.add_argument("--gate", type=Path, default=here/"gate.csv")
    args = parser.parse_args()
    info = estimate(args.results, args.soc, json.loads(args.implementation.read_text()), args.gate)
    with args.dest.open("x", encoding="utf-8") as f:
        json.dump(info, f, indent=2, allow_nan=False)
        f.write("\n")
    print("ENERGY_PASS", info["fixed24"])


if __name__ == "__main__":
    main()
