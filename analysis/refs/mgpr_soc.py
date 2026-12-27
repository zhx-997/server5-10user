import argparse
import csv
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
platform = here.parents[1]/"soc/stream72/platform"
mgpr_commit = "3980a38a1234db54f3e9405fe5410693a52cde05"
kse_commit = "a77db036aa4394c43329c1686f6f2373adab7165"
e203_commit = "9f3e34f337f5d0a1236a285871ffa2032491617a"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def firmware(files, out):
    cpu = files/"software/cpu_integration"
    executable = out/"firmware.elf"
    data = out/"firmware.bin"
    subprocess.run(["riscv64-unknown-elf-gcc", "-Os", "-ffreestanding", "-nostdlib",
                    "-nostartfiles", "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
                    "-march=rv32imac_zicsr", "-mabi=ilp32", "-DKWT_PUBLIC_PLATFORM",
                    "-I", files/"software/unified", "-I", cpu, "-T", cpu/"link.ld",
                    cpu/"startup.S", files/"software/unified_cpu/main.c", files/"driver.c",
                    files/"kernels.S", "-o", executable], check=True)
    subprocess.run(["riscv64-unknown-elf-objcopy", "-O", "binary", executable, data], check=True)
    raw = np.fromfile(data, dtype=np.uint8)
    require(0 < len(raw) <= 65536, "bad program size")
    words = np.pad(raw, (0, -len(raw) % 8)).view("<u8")
    np.savetxt(out/"fw.hex", words, fmt="%016x")
    return len(words)


def prepare(images, out, suite):
    folder = out/"build/optimization"
    frames = folder/"complete_soc/ffn_ag_mgpr/packed_inputs"
    expected = folder/"ffn_ar_area/frozen/images"
    for d in (frames, expected, out/"results"):
        d.mkdir(parents=True, exist_ok=True)
    counts = []
    for i in range(12):
        src = images/suite/f"layer{i:02d}"
        n = int((src/"count.hex").read_text(), 16)
        addr = np.loadtxt(src/"addresses.hex", dtype=np.uint32, converters=lambda v: int(v, 16))
        require(len(addr) == n and len(np.unique(addr)) == n, src)
        require(addr[0] == 0 and np.all((addr < 3168) | ((addr >= 32768) & (addr < 41280))), src)
        counts.append(n)
        for stem in ("count", "payload", "addresses"):
            shutil.copyfile(src/f"{stem}.hex", frames/f"task_{i+1:02d}_{stem}.hex")
        shutil.copyfile(src/"expected.hex", expected/f"task_{2*i+1:02d}_expected.hex")
    return counts


def build(mgpr, kse, e203, out):
    soc = mgpr/"build/optimization/complete_soc/ffn_ag_mgpr"
    core = mgpr/"build/optimization/rtl_sources/ffn_ag_mgpr/encoder"
    # The public CPU supplies its own RAM and mask ROM implementations.
    # Use the released MGPR subsystem, CPU program, arbiter and testbench.
    replacements = ("e203_subsys_main.v", "e203_subsys_top.v", "e203_subsys_perips.v")
    sources = [soc/name for name in replacements]
    includes = [platform, soc, core, mgpr/"rtl/public_encoder"]
    for d in ("core", "general", "subsys", "perips", "debug", "mems", "fab"):
        group = sorted((e203/"rtl/e203"/d).rglob("*.v"))
        includes.extend(sorted({p.parent for p in group}))
        sources.extend(p for p in group if p.name not in (*replacements, "config.v"))
    sources.extend([soc/"kwt_complete_soc.sv", soc/"kwt_loading_dma_accelerator.sv",
                    soc/"kwt_shared_dma_icb_sm40.sv", soc/"kwt_sysbus_masters.sv",
                    mgpr/"rtl/technology/kwt_sram_sm40.sv",
                    mgpr/"rtl/technology/kwt_encoder_sram_sm40.sv",
                    mgpr/"rtl/public_encoder/kwt_shared_sram_sm40.sv",
                    mgpr/"rtl/kwt_spmem16.sv", mgpr/"rtl/kwt_requantize.sv",
                    mgpr/"rtl/ffn/kwt_ffn_clock_gate.sv", *sorted(core.glob("*.sv")),
                    *(kse/f"tb/models/RAMSP{n}X16_beh.sv" for n in (128, 1024, 4096)),
                    here/"mgpr_tb.sv", here/"mgpr_shared.sv", soc/"complete_soc_tb.sv"])
    for path in sources:
        require(path.is_file(), path)
    subprocess.run(["verilator", "--binary", "--timing", "--assert", "--public-flat-rw", "--top-module",
                    "complete_soc_tb", "--Mdir", out/"obj", "-j", "2", "-Wno-fatal",
                    "-Wno-WIDTH", "-Wno-TIMESCALEMOD", "-Wno-PINMISSING",
                    "-DDISABLE_SV_ASSERTION", *[f"-I{p}" for p in includes], *sources],
                   cwd=out, check=True)


def verify(out, images, counts, suite):
    logs = (out/"soc.log").read_text().splitlines()
    require("UNIFIED_PUBLIC_ALL_PASS tasks=12" in logs, "missing firmware completion")
    entries = []
    for tag in ("SYSBUS3K_COUNTS", "UNIFIED_PUBLIC_TASK_PASS"):
        records = [dict(pair.split("=") for pair in line.split()[1:]) for line in logs
                   if line.startswith(tag+" ")]
        require(len(records) == 12, tag)
        entries.append(records)
    measurements = []
    for i, (bus, task) in enumerate(zip(*entries)):
        case = 1+2*i
        require(int(bus["case"]) == int(task["case"]) == case, case)
        require(int(task["source"]) == i and int(bus["reads"]) == counts[i], task)
        require(int(bus["acks"]) == int(bus["writes"]) == int(task["checked_physical_addresses"]) == 12672, bus)
        require(int(task["host_payload"]) == counts[i] and int(task["host_control"]) == 5, task)
        require(int(task["outputs"]) == 25344 and int(task["cycles"]) > 0, task)
        expected = images/suite/f"layer{i:02d}"/"expected.hex"
        result = out/"results"/f"task_{case:02d}_codes.hex"
        require(result.read_bytes() == expected.read_bytes(), case)
        measurements.append(dict(layer=i, words=counts[i], writes=12672,
                                 last_commit=int(bus["last_commit"]), last_ack=int(bus["last_ack"]),
                                 cycles=int(task["cycles"])))
    with (out/"soc.csv").open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(measurements[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(measurements)
    print("MGPR_SOC_PASS tasks=12 writes=152064 cycles=", sum(r["cycles"] for r in measurements))


def main():
    p = argparse.ArgumentParser()
    for name in ("mgpr", "kse", "e203", "images", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--suite", choices=("worst", "audio"), default="worst")
    a = p.parse_args()
    mgpr, kse, e203, images, out = (p.resolve() for p in (a.mgpr, a.kse, a.e203, a.images, a.output))
    for repo, expected in ((mgpr, mgpr_commit), (kse, kse_commit), (e203, e203_commit)):
        actual = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
        require(expected == actual, repo)
    out.mkdir(parents=True, exist_ok=True)
    scratch = out/"scratch"
    scratch.mkdir(exist_ok=True)
    os.environ.update(TMPDIR=str(scratch), TMP=str(scratch), TEMP=str(scratch))
    inputs = mgpr/"build/optimization/firmware/ffn_trb_threebank/input-files"
    n = firmware(inputs, out)
    counts = prepare(images, out, a.suite)
    build(mgpr, kse, e203, out)
    with (out/"soc.log").open("w") as f:
        subprocess.run([out/"obj/Vcomplete_soc_tb", "+FIRST_TASK=1", "+TASKS=12",
                        "+RESULT_DIR=results", "+FIRMWARE=fw.hex", f"+BOOT_WORDS={n}"],
                       cwd=out, stdout=f, stderr=subprocess.STDOUT, check=True, timeout=1800)
    verify(out, images, counts, a.suite)


if __name__ == "__main__":
    main()
