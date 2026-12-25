"""Check archived P8.1 against P8.2 or a fresh full-system run."""
import argparse
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
CLOCK = 150_000_000
WORDS = 99 * 256 // 2
SETS = ("worst", "base")


def require(value, detail):
    if not value:
        raise ValueError(detail)


def parse(path):
    text = path.read_text(encoding="utf-8-sig")
    sections = re.split(r"Testing (worst|base)\b", text)
    require(sections[1::2] == list(SETS), f"{path}: expected worst then base")
    results = {}
    for label, block in zip(SETS, sections[2::2]):
        tag = f"{path.name}/{label}"
        events = [tuple(map(int, r)) for r in re.findall(
            r"P8_TASK layer=(\d+) writes=(\d+) cycles=(\d+)", block)]
        require([(i, w) for i, w, _ in events] == [(i, WORDS) for i in range(12)],
                f"{tag}: dropped, duplicate or short matrix")
        cycles = [c for _, _, c in events]
        totals = re.findall(r"SOC_PERFORMANCE_TOTAL tasks=12 nice_cycles=(\d+) "
                            r"read_commands=(\d+) write_commands=(\d+) "
                            r"checked_words=(\d+) workload_cycles=(\d+)", block)
        require(len(totals) == 1, f"{tag}: totals")
        nice, reads, writes, checked, clocks = map(int, totals[0])
        require(sum(cycles) == clocks and min(cycles) > 0 and 0 < nice <= clocks,
                f"{tag}: cycle accounting")
        require(writes == checked == 12 * WORDS, f"{tag}: output count")
        require(block.count(f"SOC_EXECUTION_ALL_PASS tasks=12 checked_words={checked} boots=2") == 1,
                f"{tag}: boot or readback failure")
        traffic = [tuple(map(int, m)) for m in re.findall(
            r"P8_TRAFFIC cumulative_load=(\d+) cumulative_overlapped_weights=(\d+)", block)]
        require(len(traffic) == 12 and all(x > u and y > v for (x, y), (u, v) in
                zip(traffic, [(0, 0)] + traffic)), f"{tag}: missing load overlap")
        results[label] = (cycles, reads, [x for x, _ in traffic])
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", type=Path, nargs="?", default=HERE / "p82.log")
    cli.add_argument("--baseline", type=Path, default=HERE / "p81.log",
                     help="Archived reference log, e.g. analysis/fc1/p8.log")
    args = cli.parse_args()
    before, after = parse(args.baseline), parse(args.run)
    old = new = 0
    for label in SETS:
        a, b = before[label], after[label]
        require(a[1:] == b[1:], f"{label}: input traffic changed")
        for layer, (prev, now) in enumerate(zip(a[0], b[0])):
            print(f"{label:5} {layer:2}  {prev:7} -> {now:7}  {100*(prev/now-1):5.2f}% throughput")
        x, y = sum(a[0]), sum(b[0])
        require(y < x, f"{label}: end-to-end regression")
        old += x
        new += y
        print(f"{label}: {x:,} -> {y:,} cycles, {12*CLOCK/y:.2f} tasks/s @ 150 MHz")
    print(f"PASS 24 tasks, {24*WORDS:,} words, {old:,} -> {new:,} cycles")
    print(f"Cycles -{100*(1-new/old):.2f}% | throughput +{100*(old/new-1):.2f}%")
    print(f"At 150 MHz: {24*CLOCK/old:.2f} -> {24*CLOCK/new:.2f} tasks/s")


if __name__ == "__main__":
    main()
