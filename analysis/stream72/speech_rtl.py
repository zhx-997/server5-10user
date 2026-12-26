import argparse
import csv
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from verify import here, require


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fields(line):
    return {key: int(value) for key, value in
            (word.split("=") for word in line.split()[1:])}


def check_log(sample, lines, transactions, audio):
    require(not any("%Error" in line or "%Fatal" in line for line in lines), sample)
    require(sum(line.startswith("BOOT ") for line in lines) == 1, sample)
    records = [line for line in lines if line.startswith("STREAM_")]
    require(len(records) == 13 and records[-1].startswith("STREAM_PASS "), sample)
    rows = []
    for index, line in enumerate(records[:12]):
        require(line.startswith("STREAM_TASK "), line)
        row = fields(line)
        require(set(row) == set(audio[index]), row)
        require(row["layer"] == index and row["rows"] == 4 and row["mode"] == 3, row)
        require(row["period"] == 5 and row["acks"] == 33 and row["writes"] == 12672, row)
        require(row["reads"] == row["words"] == transactions[index]["words"] > 0, row)
        require(0 < row["dispatch"] < row["first_read"] < row["load_end"] < row["cycles"], row)
        if sample == index:
            require(row == audio[index], "speech task changed from gate simulation")
        rows.append(dict(sample=sample, **row))
    totals = fields(records[-1])
    require(totals == dict(tasks=12, words=sum(r["words"] for r in rows),
                            load=sum(r["load_end"] for r in rows),
                            cycles=sum(r["cycles"] for r in rows)), totals)
    return rows


def summary(rows):
    clocks = [r["cycles"] for r in rows]
    return dict(tasks=len(rows), cycles=sum(clocks), min_cycles=min(clocks),
                max_cycles=max(clocks), reads=sum(r["reads"] for r in rows),
                writes=sum(r["writes"] for r in rows),
                tasks_per_s=round(len(rows)*150e6/sum(clocks), 6))


def gate_reference(write_ack):
    table = {"registered": "registered_gate.csv", "commit": "gate.csv"}[write_ack]
    with (here/table).open(newline="") as stream:
        audio = [{k: int(v) for k, v in item.items() if k != "suite"}
                 for item in csv.DictReader(stream) if item["suite"] == "audio"]
    require([r["layer"] for r in audio] == list(range(12)), table)
    return audio


def archived_rows(csv_path):
    with csv_path.open(newline="") as f:
        return [{k: int(v) for k, v in row.items()} for row in csv.DictReader(f)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("sim", type=Path)
    p.add_argument("firmware", type=Path)
    p.add_argument("validation", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--write-ack", choices=("registered", "commit"), default="commit")
    p.add_argument("--check-only", action="store_true", help="Recheck a complete run without writing files")
    a = p.parse_args()
    require(a.jobs >= 1, a.jobs)
    model = a.validation / "accuracy.json"
    subprocess.run([sys.executable, "-B", here/"precision.py", "--report", model,
                    "--tasks", a.validation/"tasks", "--cases", a.validation/"cases.json"], check=True)
    reference = json.loads(model.read_text())
    n = reference["samples"]
    require(n == 600, n)
    audio = gate_reference(a.write_ack)
    signature = dict(sim=sha(a.sim), firmware=sha(a.firmware), model=sha(model))
    identity = a.output/"inputs.json"
    if a.check_only:
        require(identity.is_file(), identity)
    else:
        a.output.mkdir(parents=True, exist_ok=True)
    if identity.exists():
        require(json.loads(identity.read_text()) == signature, "changed simulation inputs")
    else:
        require(not any(a.output.iterdir()), "use an empty directory")
        with identity.open("x") as f:
            json.dump(signature, f, indent=2)

    def simulate(sample):
        case = a.validation/"rtl"/f"sample{sample:03d}"
        meta = json.loads((case/"transactions.json").read_text())
        operations = meta["transactions"]
        require(meta["sample_id"] == sample and len(operations) == 12, sample)
        for i, op in enumerate(operations):
            require(op["layer"] == i and set(op["sha256"]) == {"x", "w", "b", "y"}, i)
            for key, digest in op["sha256"].items():
                path = case / f"layer{i:02d}_{key}.hex"
                require(sha(path) == digest, path)
            if i == sample:
                require(op["sha256"] == reference["validation_tasks"][i]["sha256"], sample)
        # A complete log is reusable only with the same simulator, firmware,
        # validation report and byte-for-byte identical transaction manifest.
        log = a.output / f"sample{sample:03d}.log"
        manifest = sha(case/"transactions.json")
        if log.exists():
            lines = log.read_text().splitlines()
            require(lines[0] == manifest, "transaction manifest changed")
            return check_log(sample, lines[1:], operations, audio)
        require(not a.check_only, log)
        args = [a.sim.resolve(), f"+VEC={case.resolve()}", f"+FW={a.firmware.resolve()}",
                "+MODE=3", "+PERIOD=5", "+FIRST=0", "+LAYERS=12"]
        output = subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE).stdout
        rows = check_log(sample, output.splitlines(), operations, audio)
        with log.open("x") as f:
            f.write(manifest + "\n" + output)
        return rows

    rows = []
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for start in range(0, n, a.jobs):
            for batch in pool.map(simulate, range(start, min(start + a.jobs, n))):
                rows.extend(batch)
            print("SPEECH_RTL", len(rows)//12, n, flush=True)
    require(len(rows) == 7200 and sum(r["writes"] for r in rows) == 91238400, "missing results")
    require(signature == dict(sim=sha(a.sim), firmware=sha(a.firmware), model=sha(model)),
            "inputs changed during simulation")
    csv_path = a.output/"tasks.csv"
    if a.check_only:
        require(archived_rows(csv_path) == rows, "CSV differs from simulation records")
    else:
        with csv_path.open("x", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    report = dict(samples=n, clock_MHz=150, rows=4, period=5, mode=3,
                  matched_gate_tasks=len(audio), transactions_sha256=sha(csv_path),
                  overall=summary(rows), layers=[dict(layer=i, **summary(rows[i::12])) for i in range(12)])
    report_path = a.output/"speech_rtl.json"
    if a.check_only:
        require(json.loads(report_path.read_text()) == report, "summary differs from simulation records")
    else:
        with report_path.open("x") as f:
            json.dump(report, f, indent=2, allow_nan=False)
            f.write("\n")
    print("SPEECH_RTL_PASS", report["overall"])


if __name__ == "__main__":
    main()
