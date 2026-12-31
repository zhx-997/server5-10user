import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from verify import require


def audit(folder, private_count=72, platform_count=256):
    require((private_count, platform_count) in ((72, 256), (24, 256), (52, 160)), "macro organization")
    with (folder/"types.tsv").open() as stream:
        cells = dict(csv.reader(stream, delimiter="\t"))
    inputs = set((folder/"inputs.txt").read_text().splitlines())
    direct_inputs = set()
    flops = {name for name, cell in cells.items() if cell.startswith(("DFF", "SDFF"))}
    direct_state = set()
    pins, macros = Counter(), Counter()
    with (folder/"pins.rpt").open() as stream:
        reported = dict(line.split() for line in (next(stream), next(stream)))
        require(next(stream).strip() == "Annotated pins:", "missing annotation report")
        direct = True
        for line in stream:
            if line.strip() == "Unannotated pins:":
                direct = False
                continue
            path = line.strip()
            if direct:
                origin, path = path.split(maxsplit=1)
                require(origin == "saif", path)
            instance, separator, terminal = path.rpartition("/")
            if not separator:
                group = "input" if path in inputs else "output"
                if direct and group == "input":
                    direct_inputs.add(path)
            else:
                cell = cells[instance]
                if cell.startswith("fakeram"):
                    group = "memory"
                    macros[terminal.partition("[")[0], direct] += 1
                elif cell.startswith(("DFF", "SDFF", "DLH", "DLL")):
                    group = "sequential"
                    if instance in flops and direct and terminal in ("Q", "QN"):
                        direct_state.add(instance)
                elif cell.startswith("LOGIC"):
                    group = "tie"
                elif cell.startswith(("BUF", "CLKBUF")):
                    group = "buffer"
                elif cell.startswith("CLKGATE"):
                    group = "clock_gate"
                else:
                    group = "combinational"
            pins[group, direct] += 1
    totals = {name: sum(v for (_, flag), v in pins.items() if flag == state)
              for name, state in (("saif", True), ("unannotated", False))}
    require(totals == {k: int(v) for k, v in reported.items()}, reported)
    require(inputs and inputs == direct_inputs, "missing primary input activity")
    require(len(flops) > 0 and flops == direct_state, "missing flop output activity")
    require(macros["clk", True]+macros["clk", False] == platform_count+private_count, "missing SRAM clocks")

    def groups(counter):
        return {name: dict(saif=counter[name, True], unannotated=counter[name, False])
                for name in sorted({k for k, _ in counter})}

    return dict(pins=totals, groups=groups(pins), memory_pins=groups(macros),
                inputs=len(inputs), inputs_direct=len(direct_inputs),
                flip_flops=len(flops), flip_flops_with_q_or_qn=len(direct_state))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("dest", type=Path)
    a = p.parse_args()
    report = audit(a.directory)
    with a.dest.open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    print("PIN_AUDIT_PASS", report["pins"], "inputs", report["inputs"],
          "flops", report["flip_flops"])
