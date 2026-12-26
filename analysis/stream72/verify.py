import argparse
import csv
from pathlib import Path

here = Path(__file__).resolve().parent
columns = ("design", "suite", "layer", "rows", "mode", "period", "words", "acks",
           "reads", "writes", "dispatch", "first_read", "load_end", "cycles")
suites = ("worst", "base")
matrix = (("gpio72", 8, 3, 13), ("gpio72", 8, 0, 0),
          ("stream72", 2, 3, 5), ("stream72", 4, 3, 5), ("stream72", 8, 3, 5),
          ("stream72", 4, 1, 5), ("stream72", 4, 2, 5))
commit_matrix = tuple(("stream72_commit", *config[1:]) for config in matrix[2:])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_run(log, design, rows, mode, period):
    count = 0
    totals = []
    lines = log.read_text(encoding="utf-8").splitlines()
    marker = "GPIO" if design == "gpio72" else "STREAM"
    task = marker + "_TASK"
    passed = marker + "_PASS"
    for line in lines:
        require(not line.startswith(("%Error", "Aborting", "Traceback")), line)
        if not line.startswith((task+" ", passed+" ")):
            continue
        label, *items = line.split()
        row = {k: int(v) for k, v in (item.split("=") for item in items)}
        if label == task:
            if row["mode"] != mode:
                continue
            require(row["layer"] == len(totals) and count < 2, line)
            if design == "gpio72":
                require(row["cycles"] == row["load"]+row["dispatch"]+row["compute"], line)
                row.update(rows=8, period=period, first_read="", load_end=row["load"])
            require(row["period"] == period and row["rows"] == rows, line)
            row.update(design=design, suite=suites[count])
            totals.append(row)
        elif totals:
            require(row["tasks"] == len(totals) == 12, log)
            for key, field in (("words", "words"), ("load", "load_end"), ("cycles", "cycles")):
                require(row[key] == sum(r[field] for r in totals), line)
            yield from ({k: r[k] for k in columns} for r in totals)
            count += 1
            totals = []
    require(count == 2 and not totals, log)


def check(data):
    experiments = matrix + commit_matrix
    require(len(data) == len(experiments)*24, "incomplete experiment")
    inputs = {}
    for i, config in enumerate(experiments):
        name, rows, mode, period = config
        group = data[i*24:(i+1)*24]
        for n, row in enumerate(group):
            require(tuple(row[k] for k in ["design", "rows", "mode", "period"]) == config, row)
            require(row["suite"] == suites[n//12] and row["layer"] == n%12, row)
            words = inputs.setdefault(n, row["words"])
            require(words == row["words"] > 0 and row["writes"] == 12672, row)
            require(row["reads"] == words + (8 if name == "gpio72" else 0), row)
            require(0 < row["load_end"] < row["cycles"] and row["dispatch"] > 0, row)
            if name in ("stream72", "stream72_commit"):
                require(row["acks"] == (33 if mode >= 2 else words + 16), row)
                require(row["dispatch"] < row["first_read"] < row["cycles"], row)
                require((row["first_read"] < row["load_end"]) == bool(mode & 1), row)
                if name == "stream72_commit":
                    base = data[(i-len(commit_matrix))*24+n]
                    require(base["design"] == "stream72", config)
                    for key in ("suite", "layer", "rows", "mode", "period", "words", "acks", "reads", "writes"):
                        require(base[key] == row[key], (key, base, row))
            else:
                require(row["acks"] == (1 if mode == 3 else words), row)
        cycles = [sum(r["cycles"] for r in group if r["suite"] == s) for s in suites]
        require([sum(r["words"] for r in group if r["suite"] == s)
                 for s in suites] == [76085, 85433], config)
        print(f"{name} MAC={16*rows} mode={mode} worst={cycles[0]} base={cycles[1]} "
              f"total={sum(cycles)} tasks_per_s={24*150e6/sum(cycles):.2f}")
    print(f"PASS tasks={len(data)} writes={sum(t['writes'] for t in data)}")


def read_table(path):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        require(tuple(reader.fieldnames) == columns, path)
        return [{k: v if k in ("design", "suite") or v == "" else int(v)
                 for k, v in row.items()} for row in reader]


def save_table(path, records):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--logs", type=Path, nargs=6, metavar=("GPIO", "MAC32", "MAC64", "MAC128", "ACK", "SERIAL"))
    p.add_argument("--commit-logs", type=Path, nargs=5, metavar=("MAC32", "MAC64", "MAC128", "ACK", "SERIAL"))
    p.add_argument("--csv", type=Path, default=here / "cycles.csv")
    p.add_argument("--commit-csv", type=Path, default=here / "commit.csv")
    args = p.parse_args()
    if args.logs:
        files = [args.logs[0], *args.logs]
        records = [row for path, conf in zip(files, matrix) for row in read_run(path, *conf)]
    else:
        records = read_table(args.csv)
    if args.commit_logs:
        fast = [row for path, conf in zip(args.commit_logs, commit_matrix) for row in read_run(path, *conf)]
    else:
        fast = read_table(args.commit_csv)
    check(records+fast)
    if args.logs:
        save_table(args.csv, records)
    if args.commit_logs:
        save_table(args.commit_csv, fast)
