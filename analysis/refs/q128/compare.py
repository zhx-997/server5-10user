import argparse
import json
import math
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root/"analysis/stream24"))
from check import FREQ, fields, get_case, require, save_csv, save_json, sha


def timed_tasks(log, gate=False):
    lines = log.read_text().splitlines()
    require(not any("%Error" in s or "%Fatal" in s for s in lines), log)
    require(sum(s.startswith("SOC_PASS tasks=12 ") for s in lines) == 1, log)

    def events(key):
        entries = [fields(s) for s in lines if s.startswith(key+" ")]
        require([e["task"] for e in entries] == list(range(12)), (log, key))
        return entries

    starts, finishes, passed, host = map(events, ("POWER_BEGIN", "POWER_END", "SOC_TASK_PASS", "SOC_HOST"))
    buses = [None]*12 if gate else events("CYCLE_BUS")
    result = []
    for i, (start, end, proof, h, bus) in enumerate(zip(starts, finishes, passed, host, buses, strict=True)):
        elapsed = end["time_fs"] - start["time_fs"]
        clocks = end["cycle"] - start["cycle"]
        require(elapsed == clocks*6666667+3333333, (log, i, "endpoint"))
        require(proof["outputs"] == 25344 and proof["cycles"] > clocks, (log, i, "coverage"))
        require(h["accepted"] == h["retired"] and h["overlaps"] > 0, h)
        if bus is not None:
            require(bus["W"]+bus["X"]+bus["B"] == h["accepted"] and bus["Y"] == 12672, bus)
            require(bus["edges"] == clocks+1 and bus["decoded_w_quads"] == 4096
                    and bus["decoded_x_quads"] == 1600, bus)
        result.append(dict(layer=i, q128_fs=elapsed, q128_cycles=clocks+0.5,
                           q128_inputs=h["accepted"], q128_outputs=12672))
    return result


def stages(log):
    lines = log.read_text().splitlines()

    def counters(prefix):
        data = [fields(line) for line in lines if line.startswith(prefix+" ")]
        require([row.pop("task") for row in data] == list(range(12)), prefix)
        return data

    rows = []
    for bus, phases, core, host in zip(counters("CYCLE_BUS"), counters("CYCLE_PHASE"),
                                      counters("CYCLE_CORE"), counters("SOC_HOST"), strict=True):
        columns = ("cpu", "host", "W", "X", "B", "Y", "no_accept")
        require(sum(bus[k] for k in columns) == bus["edges"] == sum(phases.values()), "bus coverage")
        require(sum(core.values()) == phases["run"], "array states")
        require(host["overlaps"] <= host["accepted"] <= bus["host"], "host transfers")
        rows.append(dict(q128_edges=bus["edges"], q128_cpu=bus["cpu"], q128_host=bus["host"],
                         q128_overlaps=host["overlaps"], q128_no_accept=bus["no_accept"],
                         q128_idle=phases["idle"], q128_load=phases["load"],
                         q128_control=sum(phases[k] for k in ("clear", "launch", "drain", "x_clear")),
                         q128_run=phases["run"], q128_wait_x=core["wait_x"]))
    return rows


def compare(args):
    measured = timed_tasks(args.q128/"continuous.log")
    require(timed_tasks(args.q128/"reset_each_task.log") == measured, "reset timing changed")
    supplied = json.loads((args.source/"output/verification/functional.json").read_bytes())
    original = supplied["modes"]["continuous"]["records"]
    require([e["elapsed_fs"] for e in original] == [e["q128_fs"] for e in measured], "Q128 timing")
    stream, counters = get_case(args.log, args.rows, args.bits, args.period)
    same = []
    for ours, event, peer, state in zip(stream, counters, measured, stages(args.q128/"continuous.log"), strict=True):
        require(ours["layer"] == peer["layer"], "layer")
        same.append(dict(**peer, stream_cycles=ours["cycles"], stream_inputs=ours["words"],
                         stream_outputs=ours["writes"], stream_first_read=ours["first_read"],
                         stream_load_end=ours["load_end"], stream_first_mac=event["first_mac"],
                         stream_bus_cycles=event["occupancy"], **state))
    total = sum(r["stream_cycles"] for r in same)
    peer_total = math.fsum(r["q128_cycles"] for r in same)
    result = dict(layers=len(same), checked_outputs=12*99*256,
                  q128_commit="4840d2610182dcf552ccfa6fa77e867e36b3d121",
                  stream_log_sha256=sha(args.log), q128_log_sha256=sha(args.q128/"continuous.log"),
                  stream_cycles=total, q128_cycles=peer_total, stream_throughput=12*FREQ/total,
                  q128_throughput=12*FREQ/peer_total, ratio=peer_total/total,
                  faster=sum(r["stream_cycles"] < r["q128_cycles"] for r in same),
                  stream_inputs=sum(r["stream_inputs"] for r in same),
                  q128_inputs=sum(r["q128_inputs"] for r in same))
    if args.dest:
        args.dest.mkdir(parents=True, exist_ok=True)
        save_csv(args.dest/"matched.csv", same)
        save_json(args.dest/"matched.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("q128", type=Path)
    p.add_argument("log", type=Path)
    p.add_argument("--rows", type=int, choices=(4, 5), required=True)
    p.add_argument("--period", type=int, default=3)
    p.add_argument("--bits", type=int, default=14, choices=(14, 16))
    p.add_argument("--dest", type=Path)
    compare(p.parse_args())
