import argparse
import csv
import json
import math
from pathlib import Path

from check import HERE, ROOT, require, save_json, sha
from chip import detailed, equivalence, grid, repairs, replay, stage
from measure import routed

BRIDGE = "fc1_bridge"
SYSTEM = "kwt_e203_soc_top"


def read_json(path):
    return json.loads(path.read_bytes())


def bridge_repairs(folder, base):
    ref = folder/"reference"
    inputs = [line.split(maxsplit=1)[0] for line in (ref/"inputs.sha256").read_text().splitlines()]
    require(inputs == [sha(folder/"results"/base/"5_1_grt.odb"),sha(ref/"measured.spef")], "RC inputs")
    before = read_json(ref/"metrics.json")
    with (folder/"reports"/base/"reference_short_paths.tsv").open(newline="") as f:
        paths = list(csv.DictReader(f,delimiter="\t"))
    require(len({r["endpoint"] for r in paths}) == len(paths), "repeated endpoint")
    negative = sum(float(r["slack_ns"]) < 0 for r in paths)
    require(negative == before["finish__timing__drv__hold_violation_count"], "reference holds")
    require(all(float(r["slack_ns"]) <= .045 for r in paths), "hold margin")
    log = (folder/"logs"/base/"5_2_route.log").read_text().splitlines()
    require(f"BRIDGE_RCX_ENDPOINTS {len(paths)}" in log and "BRIDGE_RCX_ROUTED" in log, "repair commands")
    return dict(margin_ns=.045, endpoints=len(paths), negative=negative, inputs_sha256=inputs,
                initial_hold_ns=before["finish__timing__hold__ws"])


def system_stages(folder):
    base = Path("nangate45")/SYSTEM/"base"
    result = folder/"results"/base
    files = {}
    for suffix in ("odb", "sdc"):
        cts, grt = "4_cts."+suffix, "5_1_grt."+suffix
        files[cts] = sha(result/cts)
        files[grt] = sha(result/grt)
        require(files[cts] == sha(result/("4_1_cts."+suffix)), "clock tree handoff")
    route_log = (folder/"logs"/base/"5_1_grt.log").read_text().splitlines()
    require(route_log.count("PPI_BUFFERS 32") == 1, "peripheral read bus")
    location, = [line for line in route_log if line.startswith("WEST_PINS ")]
    positions = dict(pair.split("=") for pair in location.split()[1:])
    require(set(positions) == {"boot_y_um", "clock_y_um"}, "west edge inputs")
    return dict(west_inputs={pin:float(v) for pin,v in positions.items()},
                cts=stage(folder, "4_1_cts", "cts"),
                global_route=stage(folder, "5_1_grt", "globalroute"), inputs_sha256=files)


def physical(folder, name, macros):
    base = Path("nangate45")/name/"base"
    result = folder/"results"/base
    info = read_json(folder/"logs"/base/"6_report.json")
    geometry = routed(folder, name, macros, folder/"intact.lyrdb", folder/"wells.json")
    timing = replay(folder/"replay.log", name, geometry)
    for key in ("coverage", "limits"):
        require((folder/"replay"/(key+".rpt")).stat().st_size == 0, (name, key))
    proof = equivalence(folder/"proof", result, geometry)
    rails = (folder/"rails.log").read_text().splitlines()
    require(not any("[ERROR" in line for line in rails), name)
    for net in ("VDD", "VSS"):
        require(rails.count("RAIL_CHECK 6_final "+net) == 1, (name, net))
    die = info["finish__design__die__area"]
    require(die > 0, name)
    constraint = "stream.sdc" if name == BRIDGE else "soc.sdc"
    sdc_digest = sha(result/"1_2_yosys.sdc")
    require(sdc_digest == sha(ROOT/"physical/stream72"/constraint), "different input constraints")
    data = dict(top=name, die_um2=die, rails=["VDD", "VSS"], extracted=geometry,
                standard_um2=info["finish__design__instance__area__stdcell"],
                macros_um2=info["finish__design__instance__area__macros"],
                cells_and_macros_um2=info["finish__design__instance__area"],
                vectorless_activity_warnings=info.get("finish__flow__warnings__count:STA-2402",0),
                source_netlist_sha256=sha(result/"1_2_yosys.v"), source_sdc_sha256=sdc_digest,
                spef_check=timing, equivalence=proof, routing=detailed(folder, name),
                grid=grid(folder, name, geometry))
    if name == BRIDGE:
        data["reference_repairs"] = bridge_repairs(folder,base)
        data["timing_model_sha256"] = sha(result/"fc1_bridge_typ.lib")
        data["lef_sha256"] = sha(result/"fc1_bridge.lef")
        data["access_lef_sha256"] = sha(result/"fc1_access.lef")
        data["netlist_sha256"] = sha(folder/"bridge.v")
    else:
        data["stages"] = system_stages(folder)
        pins = data["stages"]["west_inputs"]
        final_position = "WEST_PINS clock_y_um={clock_y_um:.3f} boot_y_um={boot_y_um:.3f}".format(**pins)
        require(rails.count(final_position) == 1, "west edge pin handoff")
        data["reference_repairs"] = repairs(folder)
        data["reference_spef_sha256"] = sha(folder/"reference/measured.spef")
        data["boundary"] = read_json(folder/"boundary.json")
        require(data["boundary"]["gds_sha256"] == geometry["sha256"]["6_final.gds"], "boundary")
        require(not any(data["boundary"]["via4_markers"].values()), "via4")
    return data


def validate(data, ppa):
    require(data["clock_MHz"] == ppa["clock_MHz"] == 150, "clock")
    require(data["mapped_sha256"] == ppa["evidence"]["mapped_soc_sha256"], "mapped netlist")
    for name, count in ((BRIDGE, 24), (SYSTEM, 257)):
        block = data[name]
        extracted = block["extracted"]
        require(block["top"] == name and extracted["macros"] == count, name)
        require(math.isclose(block["standard_um2"] + block["macros_um2"], block["cells_and_macros_um2"],
                             rel_tol=1e-5) and block["cells_and_macros_um2"] < block["die_um2"], "area")
        expected = block["netlist_sha256"] if name == BRIDGE else data["platform_sha256"]
        require(block["source_netlist_sha256"] == expected, "layout input")
        sdc = "stream.sdc" if name == BRIDGE else "soc.sdc"
        require(block["source_sdc_sha256"] == sha(ROOT/"physical/stream72"/sdc), "input constraints")
        require(block["rails"] == ["VDD", "VSS"], name)
        proof = block["equivalence"]
        require(proof["final_sha256"] == extracted["sha256"]["6_final.v"], "proof netlist")
        require(proof["compared_output_bits"] > 0 and proof["common_input_bits"] > 0, "proof endpoints")
        require(proof["clock_gates_after"] >= proof["clock_gates_before"] > 0, "clock gates")
        grid_data = block["grid"]
        require(grid_data["gds_sha256"] == extracted["sha256"]["6_final.gds"], "layout")
        require(math.isclose(grid_data["width_um"]*grid_data["height_um"], block["die_um2"],
                             rel_tol=1e-5), "GDS dimensions")
        require(set(grid_data["abstract_rams"]) == {"fakeram45_1024x32","fakeram45_128x32"},
                "SRAM physical view")
        require(grid_data["grid_nm"] == 5 and not grid_data["off_grid_vertices"]
                and not grid_data["off_grid_transforms"], "manufacturing grid")
        drc = extracted["klayout"]
        require(not drc["intact_markers"] and drc["rule_categories"] == 129, "FreePDK45")
        require(set(drc["default_markers"]) <= {"WELL.4"}, "unexpected DRC marker")
        require(drc["wells"]["gds_sha256"] == grid_data["gds_sha256"], "well geometry")
        for mode in ("flat", "intact"):
            require(drc["wells"]["checks"][mode]["well4"] == 0, "well spacing")
        require(extracted["route_markers"] == 0 and block["routing"]["route__drc_errors"] == 0, "routing")
        timing = block["spef_check"]
        require(timing["unannotated_with_load"] == 0 and 0 < timing["max_load_fraction"] <= 1, name)
        for check in ("setup", "hold"):
            require(timing[check]["slack_ns"] >= 0 and timing[check]["tns_ns"] == 0, (name, check))
        print("LAYOUT_PASS", name, count, timing["setup"]["slack_ns"], timing["hold"]["slack_ns"],
              proof["compared_output_bits"])
    system = data[SYSTEM]
    macro = data[BRIDGE]
    pins = system["stages"]["west_inputs"]
    require(math.isclose(pins["clock_y_um"]-pins["boot_y_um"], 18*0.28), "west edge spacing")
    for key in ("cts", "global_route"):
        entry = system["stages"][key]
        for kind in ("setup", "hold"):
            require(entry[kind+"__ws"] >= 0 and entry[kind+"__tns"] == 0 and
                    entry["drv__"+kind+"_violation_count"] == 0, (key, kind))
    for field in ("drv__max_slew","drv__max_cap","drv__max_fanout"):
        require(system["stages"]["global_route"][field] == 0, field)
        require(all(data[name]["extracted"]["timing_ns_and_counts"][field] == 0
                    for name in (BRIDGE,SYSTEM)), field)
    require(data["chip_macro_inputs"] == [macro["access_lef_sha256"], macro["timing_model_sha256"],
            macro["extracted"]["sha256"]["6_final.gds"]], "chip macro inputs")
    require(system["boundary"]["gds_sha256"] == system["grid"]["gds_sha256"], "assembly")
    require(not any(system["boundary"]["via4_markers"].values()), "via4 spacing")


def collect():
    parser = argparse.ArgumentParser()
    for key in ("soc", "bridge", "handoff", "chip", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    netlist = sha(args.soc/"hierarchical.v")
    for folder, file in ((args.bridge, "bridge.v"), (args.handoff, "chip.v")):
        digest = [line.split(maxsplit=1)[0] for line in (folder/"sources.sha256").read_text().splitlines()]
        require(digest == [netlist, sha(folder/file)], file)
    data = dict(clock_MHz=150, mapped_sha256=netlist, platform_sha256=sha(args.handoff/"chip.v"),
                chip_macro_inputs=[s.split(maxsplit=1)[0] for s in
                                   (args.chip/"bridge_inputs.sha256").read_text().splitlines()],
                fc1_bridge=physical(args.bridge, BRIDGE, 24),
                kwt_e203_soc_top=physical(args.chip, SYSTEM, 257))
    validate(data, read_json(HERE/"results/ppa.json"))
    save_json(args.output, data)


if __name__ == "__main__":
    collect()
