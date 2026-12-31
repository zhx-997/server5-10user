import argparse
from pathlib import Path

from check import audit, fields, get_case, require, save_json, sha
from energy import breakdown, measure, report_power


def main():
    p = argparse.ArgumentParser()
    p.add_argument("soc", type=Path)
    p.add_argument("binary", type=Path)
    p.add_argument("firmware", type=Path)
    p.add_argument("rtl_log", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("dest", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--poll", action="store_true")
    mode.add_argument("--intervals", action="store_true")
    args = p.parse_args()
    folder = args.folder
    recorded = (folder/"identities.txt").read_text().splitlines()
    require(recorded == [sha(v) for v in (args.soc/"hierarchical.v", args.binary, args.firmware)],
            "simulation input changed")
    reference, events = get_case(args.rtl_log, 5, 14, 3, polling=args.poll)
    actual, clocks = get_case(folder/"window.log", 5, 14, 3, mapped=True, polling=args.poll)
    require(reference == actual, "gate vs RTL")
    for r, g in zip(events, clocks, strict=True):
        for key in ("start_gap", "x_end", "stripes", "occupancy", "polls", "wipe"):
            require(r[key] == g[key], (key, r, g))
    rows = [{k:str(v) for k,v in task.items()} for task in reference]
    pins = audit(folder/"window", private_count=24)
    require(pins["inputs"] == 136 and pins["groups"]["memory"] ==
            dict(saif=30472, unannotated=0), "SAIF coverage")
    if args.intervals:
        elapsed = sum(e["start_gap"] for e in events)
        record, = [fields(line) for line in (folder/"window.log").read_text().splitlines()
                   if line.startswith("START_INTERVALS ")]
        require(record == dict(count=11, cycles=elapsed, femtoseconds=elapsed*6666666), "interval coverage")
        stats = report_power(folder/"window", folder/"window.saif", elapsed, 11, 24)
    else:
        stats = measure(folder/"window", folder/"window.saif", folder/"window.log", rows, 24)
    require(stats["pins"] == pins["pins"], "pin count")
    split = breakdown(folder/"window/instances.rpt", False)
    require(abs(sum(split.values())-stats["watts"])<1e-10, "power sum")
    result = dict(profile="intervals" if args.intervals else "poll" if args.poll else "wfi", mapped_sha256=recorded[0],
                  database_sha256=sha(args.soc/"buffered.odb"), hex_sha256=recorded[2],
                  firmware_sha256=sha(args.firmware.with_name("stream.bin")), rtl_log_sha256=sha(args.rtl_log),
                  simulator_sha256=recorded[1], gate_log_sha256=sha(folder/"window.log"),
                  pin_coverage=pins, blocks_W=split, power=stats)
    save_json(args.dest, result)
    print("WINDOW_PASS", result["profile"], stats["throughput"], stats["watts"], stats["energy_uJ"])


if __name__ == "__main__":
    main()
