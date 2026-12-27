import argparse
import csv
from pathlib import Path

from verify import here, require

args = argparse.ArgumentParser()
args.add_argument("worst", type=Path)
args.add_argument("base", type=Path)
args.add_argument("--speech", type=Path, nargs=2, metavar=("RTL", "GATE"))
args.add_argument("--record", type=Path)
args.add_argument("--write-ack", choices=("registered", "commit"), default="commit")
args.add_argument("--rows", choices=("2", "4", "8"), default="4")
args.add_argument("--mode", choices=("2", "3"), default="3")
a = args.parse_args()
table, design = {"registered": ("cycles.csv", "stream72"),
                 "commit": ("commit.csv", "stream72_commit")}[a.write_ack]
with (here / table).open(encoding="utf-8", newline="") as f:
    rtl = [r for r in csv.DictReader(f) if r["design"] == design
           and r["mode"] == a.mode and r["rows"] == a.rows and r["period"] == "5"]
require(len(rtl) == 24, "RTL workload count")
workloads = [("worst", a.worst), ("base", a.base)]
if a.speech:
    waveform, gate = a.speech
    raw = [line for line in waveform.read_text().splitlines()
           if line.startswith(("STREAM_TASK ", "STREAM_PASS ", "%Error", "%Fatal"))]
    require(len(raw) == 13 and raw[-1].startswith("STREAM_PASS tasks=12 "), waveform)
    for i, line in enumerate(raw[:12]):
        row = dict(item.split("=") for item in line.split()[1:])
        require(int(row["layer"]) == i and int(row["writes"]) == 12672 and
                row["reads"] == row["words"] and row["mode"] == a.mode and row["rows"] == a.rows
                and row["period"] == "5" and row["acks"] == "33", line)
        first, last = int(row["first_read"]), int(row["load_end"])
        before, after = (first, last) if a.mode == "3" else (last, first)
        require(0 < int(row["dispatch"]) < before < after < int(row["cycles"]), line)
        rtl.append(dict(suite="audio", **row))
    summary = dict(item.split("=") for item in raw[-1].split()[1:])
    for k, field in (("words", "words"), ("cycles", "cycles"), ("load", "load_end")):
        require(int(summary[k]) == sum(int(row[field]) for row in rtl[-12:]), raw[-1])
    workloads.append(("audio", gate))
records = []
for name, path in workloads:
    trace = [line for line in path.read_text().splitlines()
             if line.startswith(("STREAM_TASK ", "STREAM_PASS ", "%Error", "%Fatal"))]
    require(len(trace) == 13 and trace[-1].startswith("STREAM_PASS tasks=12 "), path)
    for layer, line in enumerate(trace[:12]):
        require(line.startswith("STREAM_TASK "), line)
        observed = dict(pair.split("=") for pair in line.split()[1:])
        expected = rtl[len(records)]
        require(expected["suite"] == name and int(expected["layer"]) == layer, line)
        require(observed == {k: v for k, v in expected.items() if k not in ("design", "suite")}, line)
        records.append(observed)
    summary = dict(pair.split("=") for pair in trace[-1].split()[1:])
    for k, field in (("words", "words"), ("cycles", "cycles"), ("load", "load_end")):
        require(int(summary[k]) == sum(int(row[field]) for row in records[-12:]), trace[-1])
cycles = sum(int(row["cycles"]) for row in records)
writes = sum(int(row["writes"]) for row in records)
print(f"GATE_MATCH tasks={len(records)} cycles={cycles} words={writes}")
if a.record:
    with a.record.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["suite", *records[0].keys()], lineterminator="\n")
        w.writeheader()
        for entry, result in zip(rtl, records):
            w.writerow(dict(suite=entry["suite"], **result))
