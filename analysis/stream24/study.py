import argparse
import csv
import json
import math
from pathlib import Path

from check import FREQ, ROOT, get_case, require, save_csv, save_json, sha


def study(args):
    configurations = [
        ("W11", args.main/"audio.log", 5, 14, 3, 3, False),
        ("W12", args.w12/"audio.log", 5, 14, 3, 3, False),
        ("original_weights", args.precise/"audio.log", 5, 14, 3, 3, False),
        ("original_widths", args.y16/"audio.log", 5, 16, 3, 3, False),
        ("four_rows", args.four/"audio.log", 4, 14, 3, 3, False),
        ("poll", args.poll/"audio.log", 5, 14, 3, 3, True),
        ("period4", args.main/"period4.log", 5, 14, 4, 3, False),
        ("period5", args.main/"period5.log", 5, 14, 5, 3, False),
        ("wait_for_X", args.main/"deferred.log", 5, 14, 3, 2, False),
    ]
    groups, results = {}, []
    with (ROOT/"analysis/stream72/gate.csv").open(newline="") as f:
        original = [int(r["words"]) for r in csv.DictReader(f) if r["suite"] == "audio"]
    for name, path, rows, bits, period, mode, poll in configurations:
        data, probes = get_case(path, rows, bits, period, polling=poll, mode=mode)
        require(len(data) == 12, name)
        for task, event in zip(data, probes, strict=True):
            results.append(dict(design=name, **task, **{k:v for k,v in event.items() if k != "layer"}))
        periods = sum(r["cycles"] for r in data)
        intervals = sum(e["start_gap"] for e in probes)
        total_words = [r["words"] for r in data]
        if name in ("four_rows", "original_widths", "original_weights"):
            require(total_words == original, name)
        if name in ("period4", "period5", "wait_for_X", "poll"):
            require(total_words == groups["W11"]["payload"], name)
        groups[name] = dict(rows=rows, output_bits=bits, period=period, mode=mode,
                            payload=total_words, cycles=periods, throughput=12*FREQ/periods,
                            eleven_start_intervals=intervals, start_rate=11*FREQ/intervals,
                            wfi_cycles=sum(r["wfi"] for r in probes), polls=sum(r["polls"] for r in probes),
                            firmware_sha256=sha(path.parent/"stream.bin"), log_sha256=sha(path))
        print(name, periods, groups[name]["throughput"])
    for name in ("period4","period5","wait_for_X"):
        require(groups[name]["firmware_sha256"] == groups["W11"]["firmware_sha256"], name)
    require(len({groups[k]["firmware_sha256"] for k in
                 ("original_weights", "four_rows", "original_widths")}) == 1, "different drivers")
    require(groups["poll"]["firmware_sha256"] != groups["W11"]["firmware_sha256"], "same driver")
    args.output.mkdir(parents=True, exist_ok=True)
    save_csv(args.output/"study.csv", results)
    save_json(args.output/"study.json", groups)


def verify(directory):
    groups = json.loads((directory/"study.json").read_bytes())
    with (directory/"study.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    require(len(groups) == 9 and len(rows) == 108, "study count")
    for name, design in groups.items():
        case = [r for r in rows if r["design"] == name]
        require([int(r["layer"]) for r in case] == list(range(12)), name)
        require([int(r["words"]) for r in case] == design["payload"], name)
        require(all(int(r["writes"])*32 == 99*256*design["output_bits"] and
                    int(r["rows"]) == design["rows"] and int(r["period"]) == design["period"]
                    and int(r["mode"]) == design["mode"] for r in case), name)
        for target, key in [("cycles","cycles"), ("wfi_cycles","wfi"), ("polls","polls"),
                            ("eleven_start_intervals","start_gap")]:
            require(design[target] == sum(int(r[key]) for r in case), (name, target))
        require(math.isclose(design["throughput"], 12*FREQ/design["cycles"]), name)
        require(math.isclose(design["start_rate"], 11*FREQ/design["eleven_start_intervals"]), name)
    print("STUDY_PASS", len(groups), "configurations", len(rows), "measurements")
    return groups


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for field in ("main", "w12", "precise", "y16", "four", "poll", "output"):
        parser.add_argument(field, type=Path)
    params = parser.parse_args()
    study(params)
    verify(params.output)
