"""Run the baseline and packed memories side by side in Icarus."""
from pathlib import Path
import subprocess
import tempfile
import os

here = Path(__file__).resolve().parent
root = here.parents[2]
with tempfile.TemporaryDirectory(dir=root) as scratch:
    ref = Path(scratch) / "ref.sv"
    ref.write_text("\n".join(
        (root / f"soc/p7/rtl/kwt43_{k}ram.sv").read_text(encoding="utf8")
        .replace(f"module kwt43_{k}ram(", f"module ref_{k}ram(")
        for k in "xwy"), encoding="utf8")
    units = [root / "v4.3/tb/kwt_sram_sim.sv", root / "v4.3/rtl/kwt_sp_ram.sv",
             ref, here / "banks.sv", here / "sim.sv", here / "tb.sv"]
    files = [Path(os.path.relpath(f, scratch)).as_posix() for f in units]
    subprocess.run(["iverilog", "-g2012", "-s", "tb", "-o", "mem.vvp", *files],
                   cwd=scratch, check=True)
    for mode in ("", "+CONFLICT"):
        result = subprocess.run(["vvp", "mem.vvp"] + ([mode] if mode else []),
                                cwd=scratch, capture_output=True, text=True, timeout=30)
        if mode:
            ok = result.returncode != 0 and "single-port collision" in result.stdout
        else:
            ok = result.returncode == 0 and "PASS_PACKED" in result.stdout
        if not ok:
            raise SystemExit(result.stdout + result.stderr or "missing verification result")
        print("PASS expected same-page collision" if mode else result.stdout.strip())
