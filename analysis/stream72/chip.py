import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from measure import routed, sha
from verify import here, require

top = "kwt_e203_soc_top"
subdir = Path("nangate45")/top/"base"


def equivalence(folder, results, layout):
    def read_stats(key):
        return json.loads((folder/(key+".json")).read_text())["design"]

    clocks = []
    interfaces = []
    outputs = []
    state = []
    for role in ("gold", "gate"):
        cells = read_stats(role+".cells")["num_cells_by_type"]
        sequential = Counter()
        for master, n in cells.items():
            if master.startswith(("DFF", "SDFF", "DLH", "DLL")):
                sequential[master.split("_X")[0]] += n
        state.append(sequential)
        icg = sum(n for key, n in cells.items() if key.startswith("CLKGATE_X"))
        require(icg == len((folder/(role+".clocks")).read_text().splitlines()), role)
        clocks.append(icg)
        logic = read_stats(role+".logic")
        require(logic["num_cells"] > 0 and logic["num_submodules"] == 0, role)
        require(set(logic["num_cells_by_type"]) <= {"$_AND_", "$_NOT_", "$_OR_", "$_XOR_"}, role)
        interfaces.append(logic)
        names = (folder/(role+".outputs")).read_text().splitlines()
        require(all(name.startswith(role+"/") for name in names), role)
        outputs.append(sorted(name.split("/", 1)[1] for name in names))
    require(state[0] == state[1] and sum(state[0].values()) > 0, state)
    require(outputs[0] == outputs[1] and len(outputs[0]) == len(set(outputs[0])) > 0, "endpoints")
    copies = clocks[1]-clocks[0]
    require(copies >= 0, clocks)
    miter = read_stats("miter")
    # The only output of miter -equiv is trigger. Each extra clock
    # gate adds one cut input and two comparison outputs before aliasing.
    sources = miter["num_port_bits"]-1
    targets = interfaces[0]["num_port_bits"]+2*copies-sources
    require(interfaces[1]["num_port_bits"] == sources+targets+copies, "clock gate expansion")
    require(interfaces[0]["num_ports"]+2*copies+1 == miter["num_ports"]+len(outputs[0]),
            "compare every output port")
    proof = (folder/"proof.log").read_text()
    require("SAT proof finished - no model found: SUCCESS!" in proof and "ERROR:" not in proof, folder)
    require(sha(results/"6_final.v") == layout["sha256"]["6_final.v"], "different final netlist")
    return dict(state_cells=dict(state[0]), clock_gates_before=clocks[0], clock_gates_after=clocks[1],
                common_input_bits=sources, compared_output_bits=targets, compared_ports=len(outputs[0]),
                pre_route_sha256=sha(results/"1_synth_lec.v"), final_sha256=sha(results/"6_final.v"),
                result="equivalent combinational logic at matched state and macro boundaries")


def grid(folder, name, layout):
    data = json.loads((folder/"grid.json").read_text())
    require(data["top"] == name and data["gds_sha256"] == layout["sha256"]["6_final.gds"], name)
    require(data["grid_nm"] == 5 and data["off_grid_vertices"] == data["off_grid_transforms"] == 0, name)
    require(data["instances_in_definitions"] > 0 and sum(data["polygons_per_layer"].values()) > 0, name)
    return data


def stage(root, step, label):
    # An ORFS log can report a metric before and after timing repair.
    # The last occurrence is the value at the end of the stage.
    log = root/"logs"/subdir/f"{step}.json"
    values = json.loads(log.read_text())
    require(values[label+"__design__instance__count__macros"] == 257, label)
    out = {}
    for field in ("setup__ws", "hold__ws", "setup__tns", "hold__tns", "drv__max_cap",
                  "drv__max_slew", "drv__max_fanout", "drv__setup_violation_count",
                  "drv__hold_violation_count"):
        out[field] = values[label+"__timing__"+field]
    require(out["setup__ws"] >= 0 and out["hold__ws"] >= 0, out)
    require(out["setup__tns"] == out["hold__tns"] == 0, out)
    require(out["drv__setup_violation_count"] == out["drv__hold_violation_count"] == 0, out)
    return out


def check_handoff(source, target, prefix):
    for ext in ("sdc", "odb"):
        name = f"{prefix}.{ext}"
        before = source/"results"/subdir/name
        after = target/"results"/subdir/name
        require(before.stat().st_size > 0 and sha(before) == sha(after), name)


def detailed(root, name=top):
    metrics = json.loads((root/"logs/nangate45"/name/"base/5_2_route.json").read_text())
    data = {key: metrics["detailedroute__"+key] for key in
            ("route__drc_errors", "route__wirelength", "route__vias",
             "antenna__violating__nets", "antenna__violating__pins")}
    require(data["route__drc_errors"] == data["antenna__violating__nets"] ==
            data["antenna__violating__pins"] == 0, data)
    require(data["route__wirelength"] > 0 and data["route__vias"] > 0, data)
    return data


def repairs(root):
    reports = root/"reports"/subdir
    with (reports/"reference_short_paths.tsv").open(newline="") as f:
        short = {r["endpoint"]: float(r["slack_ns"]) for r in csv.DictReader(f, delimiter="\t")}
    with (reports/"drive_changes.tsv").open(newline="") as f:
        changes = list(csv.DictReader(f, delimiter="\t"))
    require(all(s <= 0.030 for s in short.values()), "hold margin")
    require(len({(r["instance"], r["pin"]) for r in changes}) == len(changes), "duplicate repair")
    require(all(float(r["load_fF"]) >= 0.75*float(r["limit_fF"]) for r in changes), "load margin")
    raw = (root/"logs"/subdir/"5_2_route.log").read_text().splitlines()
    require("RCX_REPAIR_ROUTED" in raw, "missing incremental routing")
    fields, = [r for r in raw if r.startswith("RCX_LOADS ")]
    counts = {k: int(v) for k, v in (pair.split("=") for pair in fields.split()[1:])}
    require(0 < counts["checked"] < 500000 and counts["selected"] == len(changes), counts)
    require(counts["over_limit"] == sum(float(r["load_fF"]) > float(r["limit_fF"]) for r in changes),
            "reference violation count")
    buffers = sum(r["repair"] == "buffer" for r in changes)
    return dict(hold_margin_ns=0.030, short_endpoints=len(short), negative_hold=sum(s < 0 for s in short.values()),
                target_load_fraction=0.75, drivers_checked=counts["checked"], over_limit=counts["over_limit"],
                resized=len(changes)-buffers, buffered=buffers)


def replay(path, name, layout):
    lines = path.read_text().splitlines()
    require(not any("[ERROR" in line or "UNANNOTATED " in line for line in lines), path)
    metrics = layout["timing_ns_and_counts"]
    out = {}
    for kind in ("setup", "hold"):
        record, = [line for line in lines if line.startswith(f"REPLAY {name} {kind} ")]
        row = dict(pair.split("=") for pair in record.split()[3:])
        ws, tns = float(row["ws"]), float(row["tns"])
        require(ws >= 0 and tns == 0, record)
        # The ORFS checkpoint rounds the period to four decimals in ns.
        require(abs(metrics[kind+"__ws"] - ws) < 0.0001, record)
        out[kind] = {"slack_ns": ws, "tns_ns": tns}
    entry, = [line for line in lines if line.startswith(f"SPEF_CHECK {name} ")]
    result = dict(field.split("=") for field in entry.split()[2:])
    out["unannotated_without_load"] = int(result["unloaded"])
    out["unannotated_with_load"] = int(result["connected"])
    require(out["unannotated_with_load"] == 0, entry)
    caps, = [line for line in lines if line.startswith(f"CAP_CHECK {name} ")]
    values = dict(field.split("=") for field in caps.split()[2:])
    out["drivers_checked"] = int(values["outputs"])
    out["max_load_fraction"] = float(values["max_ratio"])
    require(0 < out["drivers_checked"] < 500000 and int(values["violations"]) == 0, caps)
    require(0 < out["max_load_fraction"] <= 1, caps)
    return out


def collect(args):
    reference = json.loads(args.implementation.read_text())
    require(reference["write_ack"] == "commit" and reference["clock_MHz"] == 150, "configuration")
    layout = reference["layout"]["accelerator"]
    bridge = args.bridge/"results/nangate45/fc1_bridge/base"
    for name, expected in layout["sha256"].items():
        require(sha(bridge/name) == expected, name)
    cells = json.loads((args.outer/"mapped.json").read_text())["design"]["num_cells_by_type"]
    require(cells["fc1_bridge"] == 1 and cells["fakeram45_1024x32"] == 256, "chip memory")
    check_handoff(args.cts, args.grt, "4_cts")
    check_handoff(args.grt, args.chip, "5_1_grt")
    grt_log = (args.grt/"logs"/subdir/"5_1_grt.log").read_text()
    require(grt_log.splitlines().count("PPI_BUFFERS 32") == 1, "PPI read bus")
    results = dict(platform=reference["platform"], clock_MHz=reference["clock_MHz"],
                   write_ack=reference["write_ack"], top=top,
                   bridge_gds_sha256=layout["sha256"]["6_final.gds"],
                   bridge_access_sha256=sha(bridge/"fc1_access.lef"),
                   bridge_timing_sha256=sha(bridge/"fc1_bridge_typ.lib"),
                   outer_netlist_sha256=sha(args.outer/"mapped.v"),
                   cts=stage(args.cts, "4_1_cts", "cts"),
                   global_route=stage(args.grt, "5_1_grt", "globalroute"),
                   reference_repairs=repairs(args.chip),
                   detailed_route=detailed(args.chip))
    results["extracted"] = routed(args.chip, top, 257, args.intact, args.wells)
    targets = {"fc1_column": reference["layout"]["column"], "fc1_bridge": layout,
               top: results["extracted"]}
    folders = [args.column/"results/nangate45/fc1_column/base", bridge, args.chip/"results"/subdir]
    results["grid"] = {name: grid(src, name, targets[name])
                       for name, src in zip(targets, (args.column, args.bridge, args.chip), strict=True)}
    results["equivalence"] = {name: equivalence(proof, data, targets[name])
                              for name, proof, data in zip(targets, args.proof, folders, strict=True)}
    edges = json.loads((args.chip/"boundary.json").read_text())
    require(edges["top"] == top and edges["gds_sha256"] == targets[top]["sha256"]["6_final.gds"],
            "boundary GDS")
    require(edges["via4_spacing_nm"] == 160 and not any(edges["via4_markers"].values()), "via4")
    require(edges["contact_enclosure_nm"] == 5, "contact")
    uses = {k: v["instances"] for k, v in edges["clock_gates"].items() if v["instances"]}
    gates = json.loads((args.proof[2]/"gate.cells.json").read_text())["design"]["num_cells_by_type"]
    require(uses == {k: v for k, v in gates.items() if k.startswith("CLKGATE_X")}, "clock GDS")
    for key in uses:
        require(not any(edges["clock_gates"][key]["library_markers"].values()), key)
    results["boundary"] = edges
    require(results["equivalence"][top]["pre_route_sha256"] ==
            sha(args.cts/"results"/subdir/"1_synth_lec.v"), "synthesis netlist")
    results["replay"] = {name: replay(log, name, targets[name])
                         for name, log in zip(targets, args.replay)}
    report = (args.chip/"logs"/subdir/"6_report.log").read_text()
    require("[INFO RCX-0045] Extract " in report and "[INFO RCX-0443]" in report,
            "OpenRCX extraction missing")
    for rail in ("VDD", "VSS"):
        require(f"All shapes on net {rail} are connected." in report, rail)
    results["connected_power_nets"] = ["VDD", "VSS"]
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--implementation", type=Path, default=here/"implementation.json")
    p.add_argument("--replay", type=Path, nargs=3, metavar=("COLUMN", "BRIDGE", "CHIP"), required=True)
    p.add_argument("--proof", type=Path, nargs=3, metavar=("COLUMN", "BRIDGE", "CHIP"), required=True)
    for key in ("outer", "column", "bridge", "cts", "grt", "chip", "intact", "wells", "dest"):
        p.add_argument("--"+key, type=Path, required=True)
    args = p.parse_args()
    data = collect(args)
    with args.dest.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")
    print("CHIP_LAYOUT_PASS", data["extracted"]["timing_ns_and_counts"])
