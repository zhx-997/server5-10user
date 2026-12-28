import argparse
import json
import subprocess
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
reference = root / "reference"


def rtl():
    directory = here / "rtl"
    return [*sorted(directory.glob("fc1_*.sv")),
            directory / "kwt43_unpack.sv", directory / "kwt_quantize.sv",
            directory / "kwt_sp_ram.sv", directory / "kwt43_dot.sv",
            directory / "kwt_mul16_pipe.sv"]


def platform(up, write_ack="commit"):
    memory = {"registered": here/"platform/registered/kwt_shared_sram.sv",
              "commit": here/"platform/kwt_shared_sram.sv"}[write_ack]
    design = [here / "platform/kwt_e203_soc_top.v", here / "platform/e203_subsys_main.v",
              here / "platform/apb_uart.v", here / "platform/e203_subsys_top.v",
              memory]
    inc = [here / "platform", here / "tb", here / "rtl"]
    local = {p.name for p in design} | {"config.v"}
    for folder in ["core", "general", "subsys", "perips", "debug", "mems", "fab"]:
        sources = sorted((up / folder).rglob("*.v"))
        inc.extend(sorted({p.parent for p in sources}))
        design.extend(p for p in sources if p.name not in local)
    for name in ["e203_subsys_perips.v", "e203_subsys_mems.v", "apb_gpio.v",
                 "e203_lsu_ctrl.v", "e203_ifu.v", "e203_biu.v"]:
        found = [p for p in design if p.name == name]
        if len(found) != 1 or up not in found[0].parents:
            raise ValueError((name, found))
    return design, inc


def firmware(out):
    exe = out / "stream.elf"
    data = out / "stream.bin"
    subprocess.run(["riscv64-unknown-elf-gcc", "-march=rv32imac_zicsr", "-mabi=ilp32",
                    "-nostdlib", "-nostartfiles", "-Wl,--no-relax", "-T", here / "firmware/link.ld",
                    here / "firmware/stream.S", "-o", exe], check=True)
    subprocess.run(["riscv64-unknown-elf-objcopy", "-O", "binary", exe, data], check=True)
    binary = data.read_bytes()
    profiles = json.loads((reference / "py/profile42.json").read_text())["profiles"]
    table = b"".join((x+16*w+256*y).to_bytes(4, "little")
                     for x, w, y in [p["shifts"] for p in profiles])
    if not binary.endswith(table) or len(binary) > 16384 or len(binary) % 4:
        raise ValueError("Firmware format or quantization table mismatch")
    binary = binary.ljust(16384, b"\x00")
    (out / "fw.hex").write_text("".join(binary[i:i+4][::-1].hex()+"\n"
                                       for i in range(0, len(binary), 4)))


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("e203", type=Path)
    args.add_argument("out", type=Path)
    args.add_argument("--rows", type=int, choices=(2, 4, 8), default=4)
    args.add_argument("--write-ack", choices=("registered", "commit"), default="commit")
    args.add_argument("--jobs", type=int, default=3)
    mode = args.add_mutually_exclusive_group()
    mode.add_argument("--lint", action="store_true")
    mode.add_argument("--activity", action="store_true")
    a = args.parse_args()
    out = a.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    firmware(out)
    soc, inc = platform(a.e203.resolve(strict=True), a.write_ack)
    sources = [here / "tb/stream_tb.sv", here / "tb/kwt_sram_sim.sv",
               here / "tb/kwt_banked_sram.sv", *rtl(), *soc]
    options = ["--lint-only"] if a.lint else ["--binary"]
    if a.activity:
        options = ["--cc", "--exe", "--build", "--trace-saif", "--trace-underscore",
                   "--trace-max-array", "64", "--trace-max-width", "1024",
                   root / "physical/stream72/activity.cpp"]
    subprocess.run(["verilator", *options, "--timing",
                    "--assert", "--top-module", "stream_tb", "-j", str(a.jobs),
                    "--Mdir", out / "obj", "-o", out / "sim", "-Wno-fatal", "-Wno-WIDTH",
                    "-Wno-TIMESCALEMOD", "-Wno-PINMISSING", "-DDISABLE_SV_ASSERTION",
                    f"-DFC1_ROWS={a.rows}", *["-I"+str(p) for p in inc], *sources], check=True)
