import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

from compare import root, timed_tasks

sys.path.insert(0, str(root/"analysis/stream24"))
from check import FREQ, audit, fields, require, save_json, sha
from energy import breakdown, sum_instances


def soc_data(folder):
    source = folder/"area"
    total = json.loads((source/"full.json").read_bytes())["design"]
    names, cells = {}, Counter()
    expected = {"cpu": (32, 0), "shared": (128, 0), "engine": (16, 36), "control": (0, 0)}
    for block, counts in expected.items():
        row = json.loads((source/(block+".json")).read_bytes())["modules"]["\\kwt_ffn1_soc"]
        parts = row["num_cells_by_type"]
        require((parts.get("fakeram45_1024x32", 0), parts.get("fakeram45_128x32", 0)) == counts, block)
        require(row["area"] > 0 and row["num_cells"] > sum(counts), block)
        names[block] = dict(standard_um2=round(row["area"], 3), cells=row["num_cells"],
                            ram1024=counts[0], ram128=counts[1])
        cells.update(parts)
    require(cells == total["num_cells_by_type"], "missing mapped cells")
    require(round(sum(r["standard_um2"] for r in names.values()), 3) == round(total["area"],3), "area sum")
    memory = 16*16406.082 + 36*3295.740
    added = sum(r["standard_um2"] for k, r in names.items() if k != "cpu") + memory
    reused = names["cpu"]["standard_um2"] + 160*16406.082
    values = {}
    for line in (folder/"sta.log").read_text().splitlines():
        for key in ["worst slack max", "worst slack min", "tns max", "tns min"]:
            if line.startswith(key+" "):
                values[key] = float(line.split()[-1])
    require(len(values) == 4 and min(values.values()) >= 0, values)
    for key in ("limits", "coverage"):
        require((folder/(key+".rpt")).stat().st_size == 0, key)
    return dict(process="Nangate45 TT", clock_MHz=150, blocks=names, timing_ns=values,
                area_mm2=round(added/1e6,9), reused_mm2=round(reused/1e6,9),
                local_sram_mm2=round(memory/1e6,9), mapped_sha256=sha(folder/"hierarchical.v"),
                database_sha256=sha(folder/"buffered.odb"), tcm_KiB=[64,64], shared_KiB=512)


def power_data(top, result):
    folder = top/"power"
    pins = folder/"pins"
    ids = (folder/"identities.txt").read_text().splitlines()
    require(ids[0] == result["mapped_sha256"], "gate netlist")
    measured = timed_tasks(folder/"tasks.log", gate=True)
    require(measured == timed_tasks(top/"continuous.log"), "gate vs RTL timing")
    log = (folder/"tasks.log").read_text().splitlines()
    windows = [fields(s) for s in log if s.startswith("Q128_WINDOW ")]
    require(windows == [dict(id=r["layer"], fs=r["q128_fs"]) for r in measured], "SAIF windows")
    observed, = [fields(s) for s in log if s.startswith("Q128_SAIF ")]
    require(observed == dict(tasks=12, fs=sum(r["q128_fs"] for r in measured)), "SAIF time")
    diagnostics = (folder/"power.log").read_text()
    require("STA-2402" not in diagnostics and "[ERROR" not in diagnostics, "activity convergence")
    coverage = audit(pins, private_count=52, platform_count=160)
    require(coverage["inputs"] == 74 and coverage["groups"]["memory"] ==
            dict(saif=23000, unannotated=0), "macro pin coverage")
    groups = {}
    for line in (pins/"total.rpt").read_text().splitlines():
        items = line.split()
        if items and items[0] in ("Sequential","Combinational","Clock","Macro","Pad","Total"):
            groups[items[0]] = [float(x) for x in items[1:5]]
    require(len(groups) == 6, "power categories")
    memory = {}
    sections = defaultdict(list)
    for line in (pins/"memories.rpt").read_text().splitlines()[3:]:
        internal, switching, leakage, total, name = line.split()
        require(name not in memory and float(leakage)>0 and float(total)>0, name)
        memory[name] = float(total)
        key = ("private" if name.startswith("bus/accelerator/") else "shared" if name.startswith("bus/shared/")
               else "itcm" if "u_e203_itcm_ram/" in name else "dtcm" if "u_e203_dtcm_ram/" in name else None)
        require(key is not None, name)
        sections[key].append(float(total))
    counts = {name:len(values) for name,values in sections.items()}
    require(counts == dict(shared=128,private=52,itcm=16,dtcm=16), counts)
    n, = [int(line.split()[1]) for line in diagnostics.splitlines() if line.startswith("POWER_INSTANCES ")]
    leaves = sum_instances(pins/"instances.rpt", n, groups, memory, private_count=52, platform_count=160)
    split = breakdown(pins/"instances.rpt", True)
    require(math.isclose(sum(split.values()),leaves["watts"]), "block power")
    cycles = math.fsum(r["q128_cycles"] for r in measured)
    return dict(tasks=12, cycles=cycles, watts=leaves["watts"], throughput=12*FREQ/cycles,
                energy_uJ=leaves["watts"]*cycles*1e6/(12*FREQ), blocks_W=split, leaf_sum=leaves,
                groups_W=groups, memory_W={k:math.fsum(v) for k,v in sections.items()},
                saif_sha256=sha(folder/"events.saif"), firmware_sha256=ids[1],
                measured_fs=observed["fs"], pin_coverage=coverage)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("top", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    info = soc_data(args.top/"soc")
    print("Q128_AREA", info["area_mm2"], info["timing_ns"])
    if args.out:
        info["power"] = power_data(args.top, info)
        save_json(args.out, info)
        print("Q128_POWER", info["power"]["watts"], info["power"]["energy_uJ"])
