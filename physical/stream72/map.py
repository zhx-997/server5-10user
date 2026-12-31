import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root / "soc/stream72"))
from build import platform, rtl

parser = argparse.ArgumentParser()
parser.add_argument("e203", type=Path)
parser.add_argument("pdk", type=Path)
parser.add_argument("out", type=Path)
parser.add_argument("--target", choices=("soc", "bridge", "macros", "chip", "contest", "shared"), required=True)
parser.add_argument("--rows", type=int, choices=(2, 4, 5, 8), default=4)
parser.add_argument("--stream24", type=int, choices=(14, 16), metavar="BITS")
parser.add_argument("--weight-bits", type=int, choices=(11, 12))
parser.add_argument("--write-ack", choices=("registered", "commit"), default="commit")
a = parser.parse_args()
out = a.out.resolve()
out.mkdir(parents=True, exist_ok=True)
if a.stream24 and (a.rows not in (4, 5) or a.write_ack != "commit" or a.target not in ("soc", "contest", "bridge")):
    parser.error("Stream24 takes four or five rows and commit acknowledgements for soc, bridge and contest")
if not a.stream24 and a.rows == 5:
    parser.error("five MAC rows require --stream24")
if a.weight_bits and a.stream24 != 14:
    parser.error("uniform weight precision requires --stream24 14")
sources, includes = ([] if a.target in ("chip", "shared") else rtl(a.stream24)), []
if a.stream24 and a.target == "bridge":
    sources.append(here / "clock.sv")
top = "fc1_bridge"
if a.target in ("macros", "contest"):
    sources.append(here / "cells.sv")
else:
    sources.append(here / "memory.sv")
if a.target == "shared":
    top = "kwt_shared_sram"
    stage, _ = platform(a.e203.resolve(strict=True), a.write_ack)
    memory, = [p for p in stage if p.name == "kwt_shared_sram.sv"]
    sources.append(memory)
if a.target in ("soc", "chip", "contest"):
    top = "kwt_e203_soc_top"
    # Yosys resolves nested includes relative to the including header.
    # Stage unmodified upstream files without its default configuration.
    stage = Path(tempfile.mkdtemp(dir=out)) / "e203"
    shutil.copytree(a.e203.resolve(strict=True), stage, ignore=shutil.ignore_patterns("config.v"))
    soc, includes = platform(stage, a.write_ack)
    if a.target == "contest":
        sources.extend(p for p in soc if p.name != "sirv_sim_ram.v")
        sources.append(here / "kwt_banked_sram.sv")
        sources.append(here / "contest_tcm.sv")
        sources.append(here / "memory_ports.sv")
    else:
        sources.extend(p for p in soc if p.name not in ("sirv_sim_ram.v", "e203_clkgate.v"))
        sources.append(here / "clock.sv")
if a.target in ("soc", "chip"):
    sources.append(here / "tcm.sv")
for src in sources:
    if not src.is_file():
        raise FileNotFoundError(src)
env = dict(os.environ, TOP=top, TARGET=a.target, ROWS=str(a.rows), STREAM24=str(a.stream24 or 0),
           WEIGHT_BITS=str(a.weight_bits or 13),
           PDK=str(a.pdk.resolve(strict=True)), SRC=os.pathsep.join(map(str, sources)),
           INC=os.pathsep.join(map(str, includes)))
if a.target == "chip":
    if a.rows != 4:
        raise ValueError("The physical tile has four MACs")
    env["BRIDGE_PORTS"] = str(root / "soc/stream72/rtl/fc1_bridge.sv")
if a.target == "contest":
    # File lists omit both sets of declarations. DC resolves cells from .db.
    synth = [p for p in sources if p.name not in ("cells.sv", "memory_ports.sv")]
    (out / "sources.f").write_text("".join(str(p)+"\n" for p in synth))
    (out / "includes.f").write_text("".join(str(p)+"\n" for p in includes))
    flags = [f"FC1_ROWS={a.rows}"]
    if a.stream24:
        flags.extend(["FC1_STREAM24", f"FC1_BITS={a.stream24}", f"FC1_WEIGHT_BITS={a.weight_bits or 13}"])
    (out / "defines.f").write_text("".join(k+"\n" for k in flags))
subprocess.run(["yosys", "-ql", "map.log", "-c", here / "map.tcl"], cwd=out, env=env, check=True)
