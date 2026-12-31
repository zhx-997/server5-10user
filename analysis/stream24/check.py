import argparse
import csv
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "stream72"))
from compare_arrays import areas, partition
from energy import breakdown, estimate
from measure import soc_evidence
from pin_coverage import audit
from speech_rtl import fields, sha
from verify import require

SUITES = ("worst", "base", "audio")
FREQ = 150_000_000


def save_csv(path, items):
    with path.open("x", encoding="utf-8", newline="") as output:
        table = csv.DictWriter(output, fieldnames=list(items[0]), lineterminator="\n")
        table.writeheader()
        table.writerows(items)


def save_json(path, data):
    with path.open("x", encoding="utf-8", newline="") as output:
        json.dump(data, output, indent=2, allow_nan=False)
        output.write("\n")


def read_case(lines, rows, bits, period, mapped=False, polling=False, mode=3):
    require(not any("%Error" in s or "%Fatal" in s or "$fatal" in s for s in lines), "simulation failure")
    tasks = [fields(s) for s in lines if s.startswith("STREAM_TASK ")]
    events = [fields(s) for s in lines if s.startswith("STREAM24 ")]
    summary, = [fields(s) for s in lines if s.startswith("STREAM_PASS ")]
    require(len(tasks) == len(events) == 12, "missing layers")
    for i, (r, e) in enumerate(zip(tasks, events, strict=True)):
        require(r["layer"] == e["layer"] == i and r["rows"] == rows and r["mode"] == mode, r)
        require(r["period"] == period and r["words"] == r["reads"] > 0, r)
        require(r["writes"] == 99*256*bits//32, r)
        require(1 <= e["stripes"] <= 16 and r["acks"] == 2*(16+e["stripes"])-1, e)
        require(0 < r["dispatch"] < r["first_read"] < r["load_end"] < r["cycles"], r)
        require(0 < e["x_end"] < r["load_end"] and (r["first_read"] < e["x_end"]) == (mode == 3), e)
        require(e["occupancy"] == 3*r["reads"]+r["writes"] <= r["cycles"], e)
        if not mapped:
            require(r["first_read"] < e["first_mac"] < r["cycles"], e)
            if polling:
                require(e["polls"] > 0 and e["wfi"] == 0, e)
            else:
                require(e["polls"] == 0 and r["cycles"]-250 <= e["wfi"] <= r["cycles"], e)
        cleared = e["wipe"]
        require(r["writes"]+264 <= cleared <= 37128, "invalid clear range")
        if i:
            overhead = e["start_gap"] - tasks[i-1]["cycles"] - cleared
            require(overhead > 0 if polling else overhead == 84, "incorrect start interval")
        elif e["start_gap"] == 0:
            require(cleared == 37128, "first task must start with full erase")
    require(summary == dict(tasks=12, cycles=sum(r["cycles"] for r in tasks),
                            load=sum(r["load_end"] for r in tasks), words=sum(r["words"] for r in tasks)),
            "incorrect task totals")
    return tasks, events


def get_case(path, *args, **kwargs):
    lines = path.read_text().splitlines()
    require(sum(s.startswith("BOOT ") for s in lines) == 1, path)
    tasks, events = read_case(lines, *args, **kwargs)
    require(events[0]["start_gap"] == 0, "unexpected first start")
    return tasks, events


def gate(args):
    combined, diagnostic = [], []
    for suite in SUITES:
        ref, events = get_case(args.rtl/(suite+".log"), args.rows, args.bits, 3)
        actual, detail = get_case(args.power/(suite+".log"), args.rows, args.bits, 3, mapped=True)
        require(ref == actual, ("RTL and mapped tasks differ", suite))
        for source, mapped in zip(events, detail, strict=True):
            require(set(source) == set(mapped), "different counters")
            for key in set(source) - {"wfi", "first_mac"}:
                require(source[key] == mapped[key], (suite, key, source, mapped))
        combined.extend(dict(suite=suite, **r) for r in actual)
        diagnostic.extend(dict(suite=suite, **r) for r in events)
        print("GATE_MATCH", suite, sum(t["cycles"] for t in actual), sum(t["writes"] for t in actual))
    save_csv(args.power/"gate.csv", combined)
    save_csv(args.power/"events.csv", diagnostic)


def collect(args):
    db, power, area = args.build/"soc", args.build/"power", args.build/"area"
    evidence = soc_evidence(db, db, db/"sta.log", small_count=16)
    added = areas(partition(db, area), evidence["soc_mapping"], small_count=16)
    require(added["added_mm2"] < 2.25, "area")
    records = power/"gate.csv"
    with records.open(newline="") as f:
        data = list(csv.DictReader(f))
    require(len(data) == 36, "incomplete verification")
    tasks = {}
    for suite in SUITES:
        log = args.rtl/(suite+".log")
        rtl, _ = get_case(log, args.rows, args.bits, 3)
        actual = [{k: int(v) for k, v in r.items() if k != "suite"} for r in data if r["suite"] == suite]
        require(rtl == actual, suite)
        tasks[suite] = dict(cycles=sum(r["cycles"] for r in rtl), input_words=sum(r["words"] for r in rtl),
                            writes=sum(r["writes"] for r in rtl), rtl_sha256=sha(log))
    identity = dict(clock_MHz=150, write_ack="commit", tasks=tasks, **evidence)
    results = estimate(power, db, identity, records, private_count=24)
    for suite, measured in results["suites"].items():
        measured["blocks_W"] = breakdown(power/suite/"instances.rpt", False)
        require(math.isclose(math.fsum(measured["blocks_W"].values()), measured["watts"]), suite)
    pins = audit(power/"pins", private_count=24)
    require(pins["inputs"] == 136 and pins["groups"]["memory"]["unannotated"] == 0, "pin coverage")
    require(all(x["pins"] == pins["pins"] for x in results["suites"].values()), "activity coverage")
    require(sha(args.rtl/"fw.hex") == (power/"firmware.sha256").read_text().strip(), "firmware")
    require(sha(db/"hierarchical.v") == (power/"netlist.sha256").read_text().strip(), "simulated netlist")
    info = dict(process="Nangate45 TT", clock_MHz=150, rows=args.rows, macs=16*args.rows,
                output_bits=args.bits, period=3, area=added, evidence=identity,
                firmware_sha256=sha(args.rtl/"stream.bin"), hex_sha256=sha(args.rtl/"fw.hex"), gate_sha256=sha(records),
                events_sha256=sha(power/"events.csv"), power=results, coverage=pins)
    save_json(args.dest, info)
    print("PPA_PASS", args.rows, added["added_mm2"], results["suites"]["audio"]["energy_uJ"])


def check(directory):
    info = json.loads((directory/"ppa.json").read_bytes())
    require(info["process"] == "Nangate45 TT" and info["clock_MHz"] == 150, "clock")
    require(info["output_bits"] in (14, 16) and info["rows"] in (4, 5), "configuration")
    require(info["macs"] == info["rows"]*16 and info["period"] == 3, "array")
    evidence = info["evidence"]
    require(all(v >= 0 for v in evidence["soc_preplacement_ns"].values()), "timing")
    require(info["area"] == areas(info["area"]["blocks"], evidence["soc_mapping"], 16), "area")
    require(info["power"]["mapped_soc_sha256"] == evidence["mapped_soc_sha256"], "mapped netlist")
    require(info["power"]["timing_database_sha256"] == evidence["soc_buffered_sha256"]["buffered.odb"],
            "power database")
    require(info["power"]["clock_Hz"] == FREQ and info["power"]["write_ack"] == "commit", "window setup")
    require(info["gate_sha256"] == sha(directory/"gate.csv"), "gate records")
    require(info["events_sha256"] == sha(directory/"events.csv"), "RTL events")
    with (directory/"gate.csv").open(newline="") as f:
        gate_data = list(csv.DictReader(f))
    with (directory/"events.csv").open(newline="") as f:
        events = list(csv.DictReader(f))
    require(len(gate_data) == len(events) == 36, "task count")
    for suite in SUITES:
        rows = [r for r in gate_data if r["suite"] == suite]
        diagnostics = [r for r in events if r["suite"] == suite]
        require([int(r["layer"]) for r in rows] == list(range(12)), suite)
        for i, (r, event) in enumerate(zip(rows, diagnostics, strict=True)):
            require(int(event["layer"]) == i and int(r["period"]) == info["period"], suite)
            require(int(r["rows"]) == info["rows"] and int(r["mode"]) == 3, suite)
            require(int(r["words"]) == int(r["reads"]) and int(r["writes"]) == 99*256*info["output_bits"]//32, r)
            require(int(event["occupancy"]) == 3*int(r["words"])+int(r["writes"]) <= int(r["cycles"]), event)
            require(int(r["first_read"]) < int(event["first_mac"]) < int(r["load_end"]), "launch")
            require(int(event["polls"]) == 0 and int(event["wfi"]) >= int(r["cycles"])-250, "WFI")
            if i:
                require(int(event["start_gap"]) == int(rows[i-1]["cycles"])+int(event["wipe"])+84, event)
            else:
                require(int(event["start_gap"]) == 0 and int(event["wipe"]) == 37128, "initial erase")
        item = info["power"]["suites"][suite]
        cycles = sum(int(r["cycles"]) for r in rows)
        require(cycles == item["cycles"] == evidence["tasks"][suite]["cycles"], "period count")
        require(sum(int(r["words"]) for r in rows) == evidence["tasks"][suite]["input_words"], "payload")
        require(sum(int(r["writes"]) for r in rows) == evidence["tasks"][suite]["writes"], "results")
        require(item["macro_counts"] == dict(shared=128, private=24, itcm=64, dtcm=64), "memory")
        require(math.isclose(item["watts"], math.fsum(item["blocks_W"].values())), "block power")
        require(item["pins"] == info["coverage"]["pins"] and item["tasks"] == 12, "coverage")
        require(math.isclose(item["watts"], math.fsum(item["leaf_sum"]["components_W"])), "power")
        require(math.isclose(item["energy_uJ"], item["watts"]*cycles*1e6/(12*FREQ)), "energy")
        require(math.isclose(item["throughput"], 12*FREQ/cycles), "throughput")
        print(f"{suite}: {cycles} cycles, {item['throughput']:.2f}/s, "
              f"{1e3*item['watts']:.2f} mW, {item['energy_uJ']:.2f} uJ")
    print("CHECKED", info["macs"], "MAC", info["area"]["added_mm2"], "mm2")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    modes = cli.add_subparsers(required=True)
    for name, fn in (("gate", gate), ("collect", collect)):
        sub = modes.add_parser(name)
        sub.add_argument("rtl", type=Path)
        sub.add_argument("power" if name == "gate" else "build", type=Path)
        if name == "collect":
            sub.add_argument("dest", type=Path)
        sub.add_argument("--rows", type=int, required=True, choices=(4, 5))
        sub.add_argument("--bits", type=int, required=True, choices=(14, 16))
        sub.set_defaults(action=fn)
    audit_cmd = modes.add_parser("check")
    audit_cmd.add_argument("directory", type=Path)
    audit_cmd.set_defaults(action=lambda args: check(args.directory))
    a = cli.parse_args()
    a.action(a)
