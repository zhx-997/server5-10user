import argparse
import csv
import hashlib
import json
from pathlib import Path

from verify import here, require


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def routed(folder, top, macros):
    name = Path("nangate45") / top / "base"
    summary = json.loads((folder / "logs" / name / "6_report.json").read_text())
    report = folder / "reports" / name
    results = folder / "results" / name
    require((report / "5_route_drc.rpt").stat().st_size == 0, "router violations")
    require(summary["finish__design__instance__count__macros"] == macros, "macro count")
    values = {}
    for key in ("setup__ws", "hold__ws", "setup__tns", "hold__tns", "drv__max_cap",
                "drv__max_slew", "drv__max_fanout", "drv__setup_violation_count",
                "drv__hold_violation_count"):
        value = summary["finish__timing__"+key]
        require(value >= 0 if key.endswith("__ws") else value == 0, (top, key, value))
        values[key] = value
    artifacts = {}
    for ext in ("gds", "v", "def", "spef", "sdc", "odb"):
        file = results / ("6_final."+ext)
        require(file.stat().st_size > 0, file)
        artifacts[file.name] = sha(file)
    return dict(timing_ns_and_counts=values, macros=macros, route_markers=0,
                sha256=artifacts)


def check_gate_rows():
    with (here / "gate.csv").open(newline="") as f:
        gate = list(csv.DictReader(f))
    with (here / "cycles.csv").open(newline="") as f:
        rtl = [r for r in csv.DictReader(f)
               if r["design"] == "stream72" and r["mode"] == "3" and r["rows"] == "4"]
    require(len(gate) == 36 and len(rtl) == 24, "missing runs")
    for g, r in zip(gate, rtl):
        require(all(r[k] == v for k, v in g.items()), g)
    suites = {}
    for i, key in enumerate(("worst", "base", "audio")):
        rows = gate[i*12:i*12+12]
        for index, r in enumerate(rows):
            require(r["suite"] == key and int(r["layer"]) == index, r)
            require(int(r["writes"]) == 12672 and int(r["acks"]) == 33, r)
            require(int(r["words"]) == int(r["reads"]) > 0, r)
            require(int(r["dispatch"]) < int(r["first_read"]) < int(r["load_end"]) < int(r["cycles"]), r)
        c = sum(int(r["cycles"]) for r in rows)
        words = sum(int(r["writes"]) for r in rows)
        suites[key] = dict(cycles=c, tasks=12, words=words, tasks_per_s=round(12*150e6/c, 6))
    return suites


def collect(args):
    result = dict(platform="Nangate45 TT with full-width fakeram45 area", clock_MHz=150,
                  tasks=check_gate_rows(), mapping={}, layout={})
    macro_stat = json.loads((args.contest / "macros.json").read_text())["design"]
    expected = {"RAMSP128X16": 64, "RAMSP1024X16": 8, "RAMSP8KX32": 24, "RAMSP4KX64": 8}
    for k, count in expected.items():
        require(macro_stat["num_cells_by_type"][k] == count, k)
    result["contest_ports"] = expected
    result["mapped_soc_sha256"] = sha(args.soc / "hierarchical.v")
    require(sha(args.sta / "hierarchical.v") == result["mapped_soc_sha256"], "netlist changed")
    for name in ("coverage.rpt", "limits.rpt"):
        require((args.sta/name).stat().st_size == 0, name)
    timing = {}
    for line in args.sta_log.read_text().splitlines():
        for name in ("worst slack max", "worst slack min", "tns max", "tns min"):
            if line.startswith(name + " "):
                timing[name] = float(line.split()[-1])
    require(len(timing) == 4 and all(v >= 0 for v in timing.values()), timing)
    result["soc_preplacement_ns"] = timing
    result["soc_buffered_sha256"] = {k: sha(args.sta/k) for k in ("buffered.odb", "buffered.sdc", "buffered.v")}
    platform = json.loads((args.soc / "mapped.json").read_text())["design"]
    require(platform["num_cells_by_type"]["fakeram45_1024x32"] == 264, "SoC 1024")
    require(platform["num_cells_by_type"]["fakeram45_128x32"] == 64, "SoC 128")
    result["soc_mapping"] = dict(stdcell_um2=platform["area"], memory_macros=328,
                                 shared_KiB=512, itcm_KiB=256, dtcm_KiB=256)
    result["firmware_binary_sha256"] = sha(args.firmware)
    for count, folder in zip((32, 64, 128), args.arrays):
        stats = json.loads((folder / "mapped.json").read_text())["design"]
        cells = stats["num_cells_by_type"]
        require(cells["fakeram45_1024x32"] == 8 and cells["fakeram45_128x32"] == 64, cells)
        # Area entries from the two ORFS Nangate45 Liberty files in square micrometres.
        private_area = round(8*16406.082 + 64*3295.740, 3)
        result["mapping"][str(count)] = dict(stdcell_um2=stats["area"], macro_um2=private_area,
                                               total_mm2=round((stats["area"]+private_area)/1e6, 9))
    result["layout"]["column"] = routed(args.column, "fc1_column", 0)
    result["layout"]["accelerator"] = routed(args.bridge, "fc1_bridge", 88)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("contest", "soc", "column", "bridge", "firmware", "sta", "sta-log", "dest"):
        p.add_argument("--"+k, type=Path, required=True)
    p.add_argument("--arrays", type=Path, nargs=3, required=True)
    a = p.parse_args()
    result = collect(a)
    with a.dest.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    print("STREAM72_EVIDENCE", result["tasks"], result["mapping"])
