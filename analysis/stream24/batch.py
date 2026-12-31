import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

from check import FREQ, fields, get_case, read_case, require, save_csv, save_json, sha


def run_batch(start, args):
    last = min(600, start + args.batch)
    inputs = args.validation/"rtl"
    expected = []
    for n in range(start, last):
        directory = inputs / f"sample{n:03d}"
        info = json.loads((directory/"transactions.json").read_bytes())
        require(info["sample_id"] == n and len(info["transactions"]) == 12, n)
        for i, operation in enumerate(info["transactions"]):
            require(operation["layer"] == i and set(operation["sha256"]) == {"x", "w", "b", "y"}, i)
            for key, digest in operation["sha256"].items():
                path = directory/f"layer{i:02d}_{key}.hex"
                require(sha(path) == digest, path)
        expected.append(info["transactions"])
    log = args.out / f"batch{start:03d}.log"
    if not args.check_only and not log.exists():
        command = [args.rtl/"sim", f"+FW={args.rtl}/fw.hex", f"+VEC={inputs}",
                   "+MODE=3", "+PERIOD=3", "+FIRST=0", "+LAYERS=12",
                   f"+SAMPLE_FIRST={start}", f"+SAMPLE_COUNT={last-start}"]
        with log.open("x") as output:
            subprocess.run(command, stdout=output, stderr=subprocess.STDOUT, check=True)
    lines = log.read_text().splitlines()
    require(not any("%Error" in s or "%Fatal" in s for s in lines), log)
    require(sum(s.startswith("BOOT ") for s in lines) == 1, log)
    boundaries = [j for j, s in enumerate(lines) if s.startswith("SAMPLE_BEGIN ")]
    require(len(boundaries) == last-start, log)
    result = []
    for n, lo, hi, ops in zip(range(start, last), boundaries, boundaries[1:]+[len(lines)], expected, strict=True):
        require(fields(lines[lo]) == dict(id=n), lines[lo])
        tasks, events = read_case(lines[lo+1:hi], args.rows, 14, 3)
        for t, event, op in zip(tasks, events, ops, strict=True):
            require(t["words"] == op["words"], (n, t))
            if result:
                require(event["start_gap"] == result[-1]["cycles"]+event["wipe"]+84, "inter-task clear")
            else:
                require(event["start_gap"] == 0 and event["wipe"] == 37128, "cold start")
            result.append(dict(sample=n, **t, start_gap=event["start_gap"], first_mac=event["first_mac"],
                               wfi=event["wfi"], stripes=event["stripes"], wipe=event["wipe"]))
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("rtl", type=Path)
    p.add_argument("validation", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--rows", type=int, required=True, choices=(4, 5))
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--batch", type=int, default=12, choices=range(1, 17))
    p.add_argument("--check-only", action="store_true")
    p.add_argument("--timing-log", type=Path, help="12 timing inputs for the selected numeric format")
    args = p.parse_args()
    require(args.jobs > 0, "worker count")
    # Keep each log tied to the binary, image, numeric report and all case descriptors.
    accuracy = args.validation/"accuracy.json"
    info = json.loads(accuracy.read_bytes())
    require(info["samples"] == 600 and info["bits"] == 14 and info["max_layer_nrmse"] <= .03,
            "validation identity")
    inputs = args.validation/"rtl"
    stamp = dict(sim=sha(args.rtl/"sim"), firmware=sha(args.rtl/"fw.hex"), model=sha(accuracy),
                 rows=args.rows, batch=args.batch,
                 descriptors=[sha(inputs/f"sample{n:03d}/transactions.json") for n in range(600)])
    identity = args.out/"inputs.json"
    if not args.check_only and not identity.exists():
        args.out.mkdir(parents=True, exist_ok=True)
        require(not any(args.out.iterdir()), "use a new output directory")
        save_json(identity, stamp)
    require(json.loads(identity.read_bytes()) == stamp, "changed simulation inputs")
    reference, _ = get_case(args.timing_log or args.rtl/"audio.log", args.rows, 14, 3)
    rows = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for start in range(0, 600, args.batch*args.jobs):
            starts = range(start, min(600, start+args.batch*args.jobs), args.batch)
            for group in pool.map(lambda n: run_batch(n, args), starts):
                rows.extend(group)
                print("RTL_INPUTS", len(rows)//12, "of 600", flush=True)
    require(len(rows) == 7200, "missing tasks")
    for task in info["validation_tasks"]:
        n, i = task["sample_id"], task["layer"]
        item = rows[12*n+i]
        require({k: item[k] for k in reference[i]} == reference[i], "timing task changed")
        source = json.loads((inputs/f"sample{n:03d}/transactions.json").read_bytes())
        require(task["sha256"] == source["transactions"][i]["sha256"], "task hashes")
    require(sha(args.rtl/"sim") == stamp["sim"] and sha(args.rtl/"fw.hex") == stamp["firmware"]
            and sha(accuracy) == stamp["model"], "changed build")
    table = args.out/"tasks.csv"
    if args.check_only:
        from speech_rtl import archived_rows
        require(archived_rows(table) == rows, "transactions differ")
    else:
        save_csv(table, rows)
    clocks = [r["cycles"] for r in rows]
    result = dict(samples=600, tasks=len(rows), rows=args.rows, period=3, bits=14,
                  weight_bits=info["weight_bits"], firmware_sha256=sha(args.rtl/"stream.bin"),
                  simulator_sha256=stamp["sim"], validation_sha256=stamp["model"],
                  cycles=sum(clocks), min_cycles=min(clocks), max_cycles=max(clocks),
                  throughput=len(rows)*FREQ/sum(clocks), total_words=sum(r["writes"] for r in rows),
                  matched_elements=len(rows)*99*256, reads=sum(r["reads"] for r in rows),
                  wfi_cycles=sum(r["wfi"] for r in rows), csv_sha256=sha(table),
                  per_layer_cycles=[sum(clocks[i::12]) for i in range(12)])
    summary = args.out/"speech.json"
    if args.check_only:
        require(json.loads(summary.read_bytes()) == result, "summary differs")
    else:
        save_json(summary, result)
    print("RTL_7200_PASS", result["cycles"], result["throughput"], result["total_words"])


if __name__ == "__main__":
    main()
