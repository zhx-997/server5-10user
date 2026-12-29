import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
root = here.parents[2]
soc = root / "soc/stream72"
sys.path.insert(0, str(soc))
from build import firmware, platform, rtl


def main():
    p = argparse.ArgumentParser(description="Record the E203 run for the Stream72 figures.")
    p.add_argument("e203", type=Path)
    p.add_argument("tasks", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--readback", action="store_true", help="record SRAM contents after the GPIO completion signal")
    a = p.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ref = json.loads((root / "analysis/stream72/accuracy.json").read_bytes())
    task = ref["validation_tasks"][2]
    if task["sample_id"] != 2 or task["layer"] != 2:
        raise ValueError("Expected validation sample 2, encoder layer 2")
    for suffix, digest in task["sha256"].items():
        path = a.tasks / f"layer02_{suffix}.hex"
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(path)
    firmware(out)
    files, inc = platform(a.e203.resolve(strict=True))
    observer = "readback.sv" if a.readback else "observe.sv"
    sources = [soc / "tb/stream_tb.sv", soc / "tb/kwt_sram_sim.sv",
               soc / "tb/kwt_banked_sram.sv", *rtl(), *files, here / observer]
    subprocess.run(["verilator","--binary","--timing","--assert","--top-module","stream_tb",
                    "-j",str(a.jobs),"--Mdir",out / "obj","-o",out / "run",
                    "-Wno-fatal","-Wno-WIDTH","-Wno-TIMESCALEMOD","-Wno-PINMISSING",
                    "-DDISABLE_SV_ASSERTION","-DFC1_ROWS=4",
                    *["-I"+str(p) for p in inc],*sources],check=True)
    destination = f"+READBACK={out}/layer02" if a.readback else f"+EVENTS={out}/events.csv"
    subprocess.run([out / "run",f"+VEC={a.tasks.resolve()}",f"+FW={out}/fw.hex",
                    "+MODE=3","+PERIOD=5","+FIRST=2","+LAYERS=1",
                    destination],check=True)
    if a.readback and (out / "layer02.hex").read_bytes() != (a.tasks / "layer02_y.hex").read_bytes():
        raise ValueError("GPIO completion readback differs from the reference matrix")


if __name__ == "__main__":
    main()
