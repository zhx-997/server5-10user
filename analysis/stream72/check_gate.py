import argparse
import csv
from pathlib import Path

from verify import here, require

args = argparse.ArgumentParser()
args.add_argument("worst", type=Path)
args.add_argument("base", type=Path)
args.add_argument("--record", type=Path)
a = args.parse_args()
with (here / "cycles.csv").open(encoding="utf-8", newline="") as f:
    rtl = [r for r in csv.DictReader(f) if r["design"] == "stream72"
           and r["mode"] == "3" and r["rows"] == "4" and r["period"] == "5"]
require(len(rtl) == 24, "RTL workload count")
records = []
for name, path in (("worst", a.worst), ("base", a.base)):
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
