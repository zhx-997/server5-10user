import argparse
import json
from pathlib import Path

import numpy as np

from speech_rtl import archived_rows, check_log, gate_reference, sha, summary
from verify import require


def firmware(build, run):
    program = build/"stream.bin"
    init = build/"fw.hex"
    require(sha(build/"sim") == run["sim"] and sha(init) == run["firmware"], "run identity")
    # The testbench clears all 4096 ITCM words before $readmemh. Check
    # the full loaded image against the linked binary, including padding.
    raw = np.fromfile(program, dtype="<u4")
    words = np.loadtxt(init, dtype="<u4", converters=lambda field: int(field, 16), ndmin=1)
    require(len(raw)*4 == program.stat().st_size and 0 < len(raw) <= len(words) <= 4096, init)
    require(np.array_equal(np.pad(words, (0, 4096-len(words))),
                           np.pad(raw, (0, 4096-len(raw)))), "ITCM image")
    return sha(program)


def compare(validation, registered, commit, count, builds):
    left = json.loads((registered/"inputs.json").read_text())
    right = json.loads((commit/"inputs.json").read_text())
    require(left["sim"] != right["sim"], "identical simulation executables")
    image = firmware(builds[0], left)
    require(image == firmware(builds[1], right), "different programs")
    require(left["model"] == right["model"] == sha(validation/"accuracy.json"), "model")
    reference = [gate_reference("registered"), gate_reference("commit")]
    results = [[], []]
    differences = []
    for n in range(count):
        path = validation/"rtl"/f"sample{n:03d}"/"transactions.json"
        expected = json.loads(path.read_text())
        require(expected["sample_id"] == n, n)
        for index, folder in enumerate((registered, commit)):
            log = (folder/f"sample{n:03d}.log").read_text().splitlines()
            require(log[0] == sha(path), (folder, n))
            items = check_log(n, log[1:], expected["transactions"], reference[index])
            results[index].extend(items)
        for a, b in zip(results[0][-12:], results[1][-12:]):
            for key in ("sample", "layer", "mode", "rows", "period", "words", "reads", "writes", "acks"):
                require(a[key] == b[key], (key, a, b))
            differences.append(a["cycles"] - b["cycles"])
    a, b = results
    require(len(a) == len(b) == count*12, count)
    if count == 600:
        for run, rows in zip((registered, commit), results):
            require(archived_rows(run/"tasks.csv") == rows, (run, "CSV differs from simulation records"))
    totals = [summary(a), summary(b)]
    require(sum(differences) == totals[0]["cycles"] - totals[1]["cycles"], "cycle sum")
    return dict(samples=count, layers=12, clock_MHz=150, rows=4, period=5, mode=3,
                firmware_sha256=image, accuracy_sha256=left["model"],
                registered=totals[0], commit=totals[1],
                faster=sum(d > 0 for d in differences), tied=differences.count(0),
                slower=sum(d < 0 for d in differences),
                min_saved_cycles=min(differences), max_saved_cycles=max(differences),
                throughput_ratio=totals[0]["cycles"] / totals[1]["cycles"],
                by_layer=[dict(layer=i, registered=summary(a[i::12]), commit=summary(b[i::12]))
                          for i in range(12)])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("validation", "registered", "commit", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--builds", type=Path, nargs=2, metavar=("REGISTERED", "COMMIT"), required=True)
    args = p.parse_args()
    data = compare(args.validation, args.registered, args.commit, 600, args.builds)
    for name in ("registered", "commit"):
        directory = getattr(args, name)
        report = json.loads((directory/"speech_rtl.json").read_text())
        require(report["matched_gate_tasks"] == 12, name)
        for key in ("samples", "clock_MHz", "rows", "period", "mode"):
            require(report[key] == data[key], (name, key))
        require(report["transactions_sha256"] == sha(directory/"tasks.csv"), name)
        require(report["overall"] == data[name], name)
        require(report["layers"] == [dict(layer=g["layer"], **g[name]) for g in data["by_layer"]], name)
        data[name]["csv_sha256"] = report["transactions_sha256"]
    with args.output.open("x") as out:
        json.dump(data, out, indent=2, allow_nan=False)
        out.write("\n")
    print("PAIRED_RTL_PASS", data["registered"], data["commit"])
