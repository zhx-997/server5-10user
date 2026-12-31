import argparse
import csv
import hashlib
import json
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from verify import here, require


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def drc_data(path, top):
    root = ET.parse(path).getroot()
    require(root.tag == "report-database" and root.findtext("top-cell") == top, path)
    require(root.findtext("description") == "FreePDK45 DRC runset", path)
    rules = {c.text for c in root.findall("./categories/category/name")}
    require({"WELL.4", "METAL1_ANTENNA", "METAL10_ANTENNA"} <= rules, path)
    items = root.find("items")
    require(items is not None, path)
    counts = Counter(node.findtext("category").strip("'") for node in items)
    return rules, dict(counts)


def checked_layout(path, top, fingerprint, intact, wells):
    rules, counts = drc_data(path, top)
    checked_rules, after = drc_data(intact, top)
    data = json.loads(wells.read_text(encoding="utf-8"))
    require(data["top"] == top and data["gds_sha256"] == fingerprint, "different GDS")
    require(data["threshold_um"] == 0.2 and data["dbu_um"] > 0, "unexpected well geometry units")
    checks = data["checks"]
    require(set(checks) == {"flat", "deep", "intact"}, "missing well geometry check")
    require(len({x["area"] for x in checks.values()}) == 1 and checks["flat"]["area"] > 0, "well area")
    for mode, record in checks.items():
        require(all(record[k] == 0 for k in ("notch", "width", "overlap")), record)
        require(record["well4"] == (counts.get("WELL.4", 0) if mode == "deep" else 0), record)
    require(checked_rules == rules and not after and set(counts) <= {"WELL.4"}, (counts, after))
    return dict(rule_categories=len(rules), default_markers=counts, intact_markers=after,
                wells=data)


def routed(folder, top, macros, intact=None, wells=None):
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
    path = report / "6_drc.lyrdb"
    if top == "fc1_column":
        rules, counts = drc_data(path, top)
        require(not counts, counts)
        checks = dict(rule_categories=len(rules), default_markers=counts)
    else:
        checks = checked_layout(path, top, artifacts["6_final.gds"], intact, wells)
    return dict(timing_ns_and_counts=values, macros=macros, route_markers=0,
                klayout=checks, sha256=artifacts)


def check_gate_rows(records, write_ack, row_count=4, mode=3):
    table, design = {"registered": ("cycles.csv", "stream72"),
                     "commit": ("commit.csv", "stream72_commit")}[write_ack]
    with records.open(newline="") as f:
        gate = list(csv.DictReader(f))
    with (here / table).open(newline="") as f:
        rtl = [r for r in csv.DictReader(f)
               if r["design"] == design and r["mode"] == str(mode) and r["rows"] == str(row_count)]
    require(len(gate) == 36 and len(rtl) == 24, "missing runs")
    for g, r in zip(gate[:24], rtl, strict=True):
        require(g == {k: v for k, v in r.items() if k != "design"}, g)
    suites = {}
    for i, key in enumerate(("worst", "base", "audio")):
        rows = gate[i*12:i*12+12]
        for index, r in enumerate(rows):
            require(r["suite"] == key and int(r["layer"]) == index, r)
            require((r["mode"], r["rows"], r["period"]) == (str(mode), str(row_count), "5"), r)
            require(int(r["writes"]) == 12672 and int(r["acks"]) == 33, r)
            require(int(r["words"]) == int(r["reads"]) > 0, r)
            first, last = int(r["first_read"]), int(r["load_end"])
            before, after = (first, last) if mode == 3 else (last, first)
            require(0 < int(r["dispatch"]) < before < after < int(r["cycles"]), r)
        c = sum(int(r["cycles"]) for r in rows)
        words = sum(int(r["writes"]) for r in rows)
        suites[key] = dict(cycles=c, tasks=12, words=words, tasks_per_s=round(12*150e6/c, 6))
    return suites


def soc_evidence(soc, sta, sta_log, small_count=64):
    require(small_count in (16, 64), "unknown SRAM organization")
    result = dict(mapped_soc_sha256=sha(soc/"hierarchical.v"))
    require(sha(sta/"hierarchical.v") == result["mapped_soc_sha256"], "netlist changed")
    for name in ("coverage.rpt", "limits.rpt"):
        require((sta/name).stat().st_size == 0, name)
    timing = {}
    for line in sta_log.read_text().splitlines():
        for name in ("worst slack max", "worst slack min", "tns max", "tns min"):
            if line.startswith(name + " "):
                timing[name] = float(line.split()[-1])
    require(len(timing) == 4 and all(v >= 0 for v in timing.values()), timing)
    result["soc_preplacement_ns"] = timing
    result["soc_buffered_sha256"] = {k: sha(sta/k) for k in ("buffered.odb", "buffered.sdc", "buffered.v")}
    platform = json.loads((soc / "mapped.json").read_text())["design"]
    require(platform["num_cells_by_type"]["fakeram45_1024x32"] == 264, "SoC 1024")
    require(platform["num_cells_by_type"]["fakeram45_128x32"] == small_count, "SoC 128")
    result["soc_mapping"] = dict(stdcell_um2=platform["area"], memory_macros=264+small_count,
                                 shared_KiB=512, itcm_KiB=256, dtcm_KiB=256)
    return result


def collect(args):
    result = dict(platform="Nangate45 TT with full-width fakeram45 area", clock_MHz=150,
                  write_ack=args.write_ack, tasks=check_gate_rows(args.gate, args.write_ack),
                  mapping={}, layout={})
    macro_stat = json.loads((args.contest / "macros.json").read_text())["design"]
    expected = {"RAMSP128X16": 64, "RAMSP1024X16": 8, "RAMSP8KX32": 24, "RAMSP4KX64": 8}
    for k, count in expected.items():
        require(macro_stat["num_cells_by_type"][k] == count, k)
    result["contest_ports"] = expected
    result.update(soc_evidence(args.soc, args.sta, args.sta_log))
    result["firmware_binary_sha256"] = sha(args.firmware)
    controllers = {}
    for name, folder in zip(("registered", "commit"), args.shared):
        control = json.loads((folder/"mapped.json").read_text())["design"]
        require(control["num_cells_by_type"]["fakeram45_1024x32"] == 128, name)
        require(0 < control["area"], name)
        controllers[name] = control["area"]
    result["shared_controller_stdcell_um2"] = controllers
    for count, folder in zip((32, 64, 128), args.arrays):
        stats = json.loads((folder / "mapped.json").read_text())["design"]
        cells = stats["num_cells_by_type"]
        require(cells["fakeram45_1024x32"] == 8 and cells["fakeram45_128x32"] == 64, cells)
        # Area entries from the two ORFS Nangate45 Liberty files in square micrometres.
        private_area = round(8*16406.082 + 64*3295.740, 3)
        bridge = stats["area"] + private_area
        result["mapping"][str(count)] = dict(stdcell_um2=stats["area"], macro_um2=private_area,
            bridge_mm2=round(bridge/1e6, 9),
            total_mm2=round((bridge+controllers[args.write_ack])/1e6, 9))
    result["layout"]["column"] = routed(args.column, "fc1_column", 0)
    result["layout"]["accelerator"] = routed(args.bridge, "fc1_bridge", 88,
                                             args.intact, args.wells)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("contest", "soc", "column", "bridge", "firmware", "sta", "sta-log",
              "intact", "wells", "dest"):
        p.add_argument("--"+k, type=Path, required=True)
    p.add_argument("--arrays", type=Path, nargs=3, required=True)
    p.add_argument("--gate", type=Path, default=here/"gate.csv")
    p.add_argument("--shared", type=Path, nargs=2, metavar=("REGISTERED", "COMMIT"), required=True)
    p.add_argument("--write-ack", choices=("registered", "commit"), default="commit")
    a = p.parse_args()
    result = collect(a)
    with a.dest.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    print("STREAM72_EVIDENCE", result["tasks"], result["mapping"])
