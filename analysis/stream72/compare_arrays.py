import argparse
import csv
import json
import math
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from energy import estimate
from measure import check_gate_rows, sha, soc_evidence
from pin_coverage import audit
from verify import here, require


configs = ((2, 3, "commit", "gate_r2.csv"), (4, 3, "commit", "gate.csv"),
           (8, 3, "commit", "gate_r8.csv"), (4, 2, "commit", "gate_serial.csv"),
           (4, 3, "registered", "registered_gate.csv"))


def workload(records):
    keys = ("suite", "layer", "period", "words", "acks", "reads", "writes")
    with records.open(newline="") as f:
        return [tuple(row[k] for k in keys) for row in csv.DictReader(f)]


def fixed_traffic(records):
    with records.open(newline="") as f:
        tasks = [r for r in csv.DictReader(f) if r["suite"] in ("worst", "base")]
    require(len(tasks) == 24, "fixed workload")
    loads, reads, writes = (sum(int(r[k]) for r in tasks) for k in ("words", "reads", "writes"))
    # The single-port controller accepts no new command during a pending read response.
    return dict(load_writes=loads, reads=reads, result_writes=writes,
                commit_min_cycles=loads+2*reads+writes)


def inputs(fixed, validation, manifest):
    pinned = json.loads(manifest.read_bytes())
    accuracy = validation/"accuracy.json"
    model = json.loads(accuracy.read_bytes())
    require(model["samples"] == 600 and 0 <= model["max_layer_nrmse"] <= 0.03, "model accuracy")
    require([r["layer"] for r in model["validation_tasks"]] == list(range(12)), "audio layers")
    require(all(0 <= r["nrmse"] <= 0.03 for r in model["validation_tasks"]), "per-task accuracy")
    groups = {}
    for suite, folder in (("worst", fixed/"worst"), ("base", fixed/"base"),
                          ("audio", validation/"tasks")):
        for layer in range(12):
            hashes = {k: sha(folder/f"layer{layer:02d}_{k}.hex") for k in ("x", "w", "b", "y")}
            if suite == "audio":
                require(hashes == model["validation_tasks"][layer]["sha256"], layer)
            else:
                for part, digest in hashes.items():
                    name = f"streams/{suite}/layer{layer:02d}_{part}.hex"
                    require(digest == pinned[name], name)
            key = tuple(hashes[k] for k in ("x", "w", "b"))
            item = groups.setdefault(key, dict(output=hashes["y"], tasks=[]))
            require(item["output"] == hashes["y"], "same operands, different reference output")
            item["tasks"].append(dict(suite=suite, layer=layer))
    return dict(fixed_manifest_sha256=sha(manifest), accuracy_sha256=sha(accuracy),
                executions=sum(len(item["tasks"]) for item in groups.values()),
                distinct_operands=len(groups),
                repeated=[item["tasks"] for item in groups.values() if len(item["tasks"]) > 1])


def partition(soc, directory):
    mapped = json.loads((soc/"mapped.json").read_text())["design"]
    full = json.loads((directory/"full.json").read_text())["design"]
    require(full["num_cells_by_type"] == mapped["num_cells_by_type"], "different SoC cell inventory")
    require(round(full["area"], 3) == round(mapped["area"], 3), "different SoC area")
    counts, blocks = Counter(), {}
    for name in ("bridge", "shared", "cpu", "other"):
        item = json.loads((directory/(name+".json")).read_text())["modules"]["\\kwt_e203_soc_top"]
        cells = item["num_cells_by_type"]
        counts.update(cells)
        blocks[name] = dict(stdcell_um2=round(item["area"], 3), cells=item["num_cells"],
                            ram1024=cells.get("fakeram45_1024x32", 0), ram128=cells.get("fakeram45_128x32", 0))
    require(counts == full["num_cells_by_type"], "missing or double-counted cells")
    return blocks


def areas(blocks, soc, small_count=64):
    require(small_count in (16, 64), "unknown SRAM organization")
    expected = dict(bridge=(8, small_count), shared=(128, 0), cpu=(128, 0), other=(0, 0))
    require(set(blocks) == set(expected), "area groups")
    for key, pair in expected.items():
        b = blocks[key]
        require((b["ram1024"], b["ram128"]) == pair and b["stdcell_um2"] > 0, key)
    standard = math.fsum(b["stdcell_um2"] for b in blocks.values())
    require(round(standard, 3) == round(soc["stdcell_um2"], 3), "standard cell area")
    # Count full-width Nangate45 proxy RAMs, including the unused upper bits.
    small = 8*16406.082 + small_count*3295.740
    shared = 128*16406.082
    tcm = 128*16406.082
    added = blocks["bridge"]["stdcell_um2"] + blocks["shared"]["stdcell_um2"] + small
    reused = blocks["cpu"]["stdcell_um2"] + blocks["other"]["stdcell_um2"] + shared + tcm
    return dict(blocks=blocks, local_ram_um2=round(small, 3), shared_ram_um2=round(shared, 3),
                tcm_um2=round(tcm, 3), added_mm2=round(added/1e6, 9), reused_mm2=round(reused/1e6, 9),
                soc_mm2=round((added+reused)/1e6, 9))


def evaluate(rows, soc, activity, area_dir, reference, mode=3, write_ack="commit"):
    records = activity/"gate.csv"
    tasks = check_gate_rows(records, write_ack, rows, mode)
    measurements = soc_evidence(soc, soc, soc/"sta.log")
    area = areas(partition(soc, area_dir), measurements["soc_mapping"])
    identity = dict(clock_MHz=150, write_ack=write_ack, tasks=tasks, **measurements)
    if rows == 4 and write_ack == "commit":
        for name, value in measurements.items():
            require(reference[name] == value, name)
        if mode == 3:
            require(reference["tasks"] == tasks, "reference cycles")
    power = estimate(activity, soc, identity, records)
    coverage = audit(activity/"pins")
    require(coverage["groups"]["memory"] == dict(saif=35560, unannotated=0), "SRAM pins")
    require(coverage["inputs"] == 136, "SoC inputs")
    for name, values in power["suites"].items():
        require(values["pins"] == coverage["pins"], name)
    return dict(rows=rows, macs=16*rows, mode=mode, write_ack=write_ack,
                gate_csv_sha256=sha(records), area_mm2=area["added_mm2"], area=area,
                preplacement_ns=measurements["soc_preplacement_ns"],
                soc_mapping=measurements["soc_mapping"], pin_coverage=coverage, power=power)


def local_comparison(designs):
    # Only the three measured designs and the same twelve audio tasks
    # enter this calculation. Official cohort extrema are unavailable.
    require([d["macs"] for d in designs] == [32, 64, 128], "array sizes")
    audio = [d["power"]["suites"]["audio"] for d in designs]
    require(all(s["tasks"] == 12 for s in audio), "twelve audio tasks required")
    fastest = max(s["throughput"] for s in audio)
    lowest = min(s["energy_uJ"] for s in audio)
    smallest = min(d["area_mm2"] for d in designs)

    def weighted(weight, numerator, denominator):
        ratio = Decimal(str(numerator)) / Decimal(str(denominator))
        require(0 < ratio <= 1, ratio)
        return (weight*ratio).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    rows = []
    for d, task in zip(designs, audio, strict=True):
        throughput = weighted(8, task["throughput"], fastest)
        energy = weighted(8, lowest, task["energy_uJ"])
        area = weighted(4, smallest, d["area_mm2"])
        rows.append(dict(macs=d["macs"], throughput=float(throughput), energy=float(energy),
                         area=float(area), total=float(throughput+energy+area)))
    return dict(scope="Three local arrays, 12 audio tasks, Nangate45 TT",
                max_tasks_per_s=fastest, min_energy_uJ=lowest, min_area_mm2=smallest,
                relative_efficiency=rows)


def check_summary(result, reference, records):
    """Recompute the published metrics using only the five task tables and summary data."""
    require(result["clock_MHz"] == reference["clock_MHz"] == 150 and result["period"] == 5, "clock")
    require(result["firmware_binary_sha256"] == reference["firmware_binary_sha256"], "firmware")
    require(result["inputs"]["executions"] == 36, "workload size")
    cases = [*result["designs"], result["load_then_read"], result["registered"]]
    common = workload(records[1])
    traffic = fixed_traffic(records[1])
    require(result["fixed24_bus"] == traffic, "shared SRAM transfers")
    for key in ("mapped_soc_sha256", "timing_database_sha256"):
        ids = [case["power"][key] for case in cases]
        require(len(set(ids)) == 4 and ids[1] == ids[3], "unexpected hardware grouping")
    require(cases[1]["area"] == cases[3]["area"], "different area for the same hardware")
    activities = set()
    for design, config, path in zip(cases, configs, records, strict=True):
        rows, mode, ack, _ = config
        require((design["rows"], design["macs"], design["mode"], design["write_ack"]) ==
                (rows, 16*rows, mode, ack), config)
        require(sha(path) == design["gate_csv_sha256"] and workload(path) == common, path)
        groups = check_gate_rows(path, ack, rows, mode)
        if (rows, mode, ack) == (4, 3, "commit"):
            require(reference["tasks"] == groups, "reference workload")
            require(reference["mapped_soc_sha256"] == design["power"]["mapped_soc_sha256"], "4x16 netlist")
        slack = design["preplacement_ns"]
        require(slack["tns max"] == slack["tns min"] == 0 and
                min(slack["worst slack max"], slack["worst slack min"]) >= 0, "timing")
        pins = design["pin_coverage"]
        require(pins["inputs"] == pins["inputs_direct"] == 136 and
                pins["flip_flops"] == pins["flip_flops_with_q_or_qn"] > 0 and
                pins["groups"]["memory"] == dict(saif=35560, unannotated=0), "activity coverage")
        area = areas(design["area"]["blocks"], design["soc_mapping"])
        require(area == design["area"] and area["added_mm2"] == design["area_mm2"], "area")
        require(area["local_ram_um2"] == reference["mapping"][str(16*rows)]["macro_um2"], "local SRAM")
        power = design["power"]
        require(power["write_ack"] == ack and power["clock_Hz"] == 150000000, "power configuration")
        require(set(power["suites"]) == set(groups), "task suites")
        joules = {}
        for name, group in groups.items():
            sample = power["suites"][name]
            require(sample["pins"] == design["pin_coverage"]["pins"], name)
            require(sample["tasks"] == group["tasks"] and sample["cycles"] == group["cycles"], name)
            watts = math.fsum(sample["leaf_sum"]["components_W"])
            duration = group["cycles"]/power["clock_Hz"]
            joules[name] = watts*duration
            require(watts == sample["watts"] > 0 and duration == sample["seconds"], name)
            require(math.isclose(sample["energy_uJ"], joules[name]*1e6/group["tasks"], rel_tol=1e-12),
                    "energy")
            require(math.isclose(sample["throughput"], group["tasks"]/duration, rel_tol=1e-12), "rate")
            activities.add(sample["saif_sha256"])
        fixed = power["fixed24"]
        cycles = groups["worst"]["cycles"] + groups["base"]["cycles"]
        total = joules["worst"] + joules["base"]
        require(fixed["tasks"] == 24 and fixed["cycles"] == cycles, "fixed inputs")
        require(cycles >= traffic["commit_min_cycles"], "impossible SRAM service time")
        for key, value in (("watts", total*power["clock_Hz"]/cycles), ("energy_uJ", total*1e6/24),
                           ("throughput", 24*power["clock_Hz"]/cycles)):
            require(math.isclose(fixed[key], value, rel_tol=1e-12), key)
    require(len(activities) == 15, "reused activity")
    require(result["local_comparison"] == local_comparison(result["designs"]), "relative efficiency")


def compare(args):
    ref = json.loads(args.implementation.read_text())
    require(ref["clock_MHz"] == 150 and ref["write_ack"] == "commit", "configuration")
    program = ref["firmware_binary_sha256"]
    require(all(sha(b/"stream.bin") == program for b in args.builds), "firmware")
    require(len({sha(b/"fw.hex") for b in args.builds}) == 1, "ITCM image")
    folders = [*args.activity, args.sequential, args.registered[1]]
    common = workload(args.activity[1]/"gate.csv")
    require(all(workload(d/"gate.csv") == common for d in folders), "different tasks")
    verified = inputs(*args.vectors, args.manifest)
    values = [evaluate(r, s, p, d, ref) for r, s, p, d in
              zip((2, 4, 8), args.soc, args.activity, args.areas[:3], strict=True)]
    require(all(a["soc_mapping"]["stdcell_um2"] < b["soc_mapping"]["stdcell_um2"]
                for a, b in zip(values, values[1:])), "check mapped multipliers")
    serial = evaluate(4, args.soc[1], args.sequential, args.areas[1], ref, mode=2)
    old = evaluate(4, args.registered[0], args.registered[1], args.areas[3], ref, write_ack="registered")
    result = dict(platform=ref["platform"], clock_MHz=150, firmware_binary_sha256=program,
                  inputs=verified, local_comparison=local_comparison(values),
                  fixed24_bus=fixed_traffic(args.activity[1]/"gate.csv"),
                  period=5, designs=values, load_then_read=serial, registered=old)
    check_summary(result, ref, [folder/"gate.csv" for folder in folders])
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    commands = cli.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="check the published tables and recompute all five configurations")
    check.add_argument("--accuracy", type=Path, default=here/"accuracy.json")
    parser = commands.add_parser("collect", help="collect results from gate simulations and power reports")
    for subcommand in (check, parser):
        subcommand.add_argument("--manifest", type=Path, default=here.parents[1]/"reference/py/stream_manifest.json")
    for key in ("soc", "activity", "builds"):
        parser.add_argument("--"+key, nargs=3, type=Path, required=True, metavar=("R2", "R4", "R8"))
    parser.add_argument("--areas", nargs=4, type=Path, required=True, metavar=("R2", "R4", "R8", "REGISTERED"))
    parser.add_argument("--sequential", type=Path, required=True)
    parser.add_argument("--registered", nargs=2, type=Path, required=True, metavar=("SOC", "ACTIVITY"))
    parser.add_argument("--vectors", nargs=2, type=Path, required=True, metavar=("FIXED", "VALIDATION"))
    parser.add_argument("--implementation", type=Path, default=here/"implementation.json")
    parser.add_argument("--dest", type=Path, required=True)
    args = cli.parse_args()
    if args.command == "collect":
        result = compare(args)
        with args.dest.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, indent=2, allow_nan=False)
            f.write("\n")
    else:
        result = json.loads((here/"arrays.json").read_text())
        require(result["inputs"]["distinct_operands"] == 35, "published inputs")
        require(result["inputs"]["fixed_manifest_sha256"] == sha(args.manifest), "fixed inputs")
        require(result["inputs"]["accuracy_sha256"] == sha(args.accuracy), "audio inputs")
        check_summary(result, json.loads((here/"implementation.json").read_text()),
                      [here/name for _, _, _, name in configs])
        require(result["designs"][1]["power"] == json.loads((here/"power.json").read_text()), "4x16 power")
        require(result["designs"][1]["pin_coverage"] == json.loads((here/"pin_coverage.json").read_text()),
                "4x16 pins")
    print("SRAM_24", result["fixed24_bus"])
    for design in [*result["designs"], result["load_then_read"], result["registered"]]:
        fixed = design["power"]["fixed24"]
        print(f"ARRAY_PASS macs={design['macs']} mode={design['mode']} ack={design['write_ack']} "
              f"fixed24_cycles={fixed['cycles']} tasks_per_s={fixed['throughput']:.2f} "
              f"power_mW={1000*fixed['watts']:.2f} energy_uJ={fixed['energy_uJ']:.2f} "
              f"added_mm2={design['area_mm2']:.6f}")
    for row in result["local_comparison"]["relative_efficiency"]:
        print(f"AUDIO_12_LOCAL macs={row['macs']} throughput={row['throughput']:.2f} "
              f"energy={row['energy']:.2f} area={row['area']:.2f} total={row['total']:.2f}")
