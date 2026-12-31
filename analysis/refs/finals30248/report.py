import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"stream24"))
from check import FREQ, get_case, require, save_json, sha


def mapped(folder):
    std = {}
    cells = Counter()
    for block in ("engine", "csr", "shared"):
        module = json.loads((folder/(block+".json")).read_bytes())["modules"]["\\finals30248_components"]
        parts = module["num_cells_by_type"]
        counts = (parts.get("fakeram45_1024x32", 0), parts.get("fakeram45_128x32", 0))
        require(counts == {"engine": (7, 24), "csr": (0, 0), "shared": (128, 0)}[block], block)
        cells.update(parts)
        std[block] = module["area"]
    design = json.loads((folder/"mapped.json").read_bytes())["design"]
    require(cells == design["num_cells_by_type"], "component inventory")
    require(math.isclose(math.fsum(std.values()), design["area"]), "component area")
    memory = 7*16406.082+24*3295.740
    timing = {}
    for line in (folder/"sta.log").read_text().splitlines():
        for key in ("worst slack max", "worst slack min", "tns max", "tns min"):
            if line.startswith(key+" "):
                timing[key] = float(line.split()[-1])
    require(len(timing) == 4 and (folder/"coverage.rpt").stat().st_size == 0, timing)
    require((folder/"limits.rpt").stat().st_size == 0, "check electrical limits")
    return dict(scope="public attachment, CSR and shared SRAM controller",
                process="Nangate45 TT", standard_um2=std, private_um2=round(memory, 3),
                added_mm2=round((memory+design["area"])/1e6, 9), timing_ns=timing,
                mapped_sha256=sha(folder/"mapped.v"))


def report(args):
    source = args.run/"stream"
    engine = (args.run/"engine.log").read_text().splitlines()
    require(not any("ERROR" in line or "FATAL" in line for line in engine), "peer simulation")
    require([line for line in engine if line.startswith("PASS CONTINUOUS TASK ")] == [
        f"PASS CONTINUOUS TASK {i} RAW 25344 QUANT 25344 WORDS 9504" for i in range(14)], "engine")
    require(engine.count("PASS CONTINUOUS14 FULL ENGINE VALUES 354816") == 1, "continuous tasks")
    tasks, events = get_case(args.run/"stream24.log", 5, 14, 3)
    samples = json.loads((source/"samples.json").read_bytes())
    for sample, task, event in zip(samples, tasks, events, strict=True):
        i = sample["layer"]
        require(task["layer"] == i, "layer")
        for key, digest in sample["stream_sha256"].items():
            require(sha(source/f"layer{i:02d}_{key}.hex") == digest, (i, key))
        sample.update(words=task["words"], writes=task["writes"], cycles=task["cycles"],
                      occupancy=event["occupancy"])
    elapsed = sum(row["cycles"] for row in samples)
    data = dict(peer_commit="c95f59e2cee6b38d868c2ac205c1ec831e48bd64",
                peer_engine_cases=14, peer_engine_elements=14*25344,
                peer_engine_log_sha256=sha(args.run/"engine.log"), public_mapping=mapped(args.area),
                reference="FP64 from the published 30248 inputs and identical KWT-1 weights",
                stream_firmware_sha256=(args.run/"firmware.sha256").read_text().strip(),
                stream_log_sha256=sha(args.run/"stream24.log"), stream_cycles=elapsed,
                stream_tasks_per_s=len(samples)*FREQ/elapsed, samples=samples)
    save_json(args.output, data)
    print("FINALS_PASS", data["stream_cycles"], data["stream_tasks_per_s"], data["public_mapping"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for param in ("run", "area", "output"):
        cli.add_argument(param, type=Path)
    report(cli.parse_args())
