"""Account for 32-bit loader writes from the frozen NICE read traces.

Run from the repository root after generating v4.3 vectors, or pass the
path to vec/streams. This model does not simulate bus stalls or runtime.
"""
import argparse
from pathlib import Path


def counts(directory):
    reads = [int(x, 16) for x in (directory / "reads.hex").read_text().split()]
    if len(reads) != 12:
        raise ValueError(f"{directory}: expected 12 tasks")
    fixed = 4096 + 16384 + 256
    mailbox = 6
    progress = 1 + 256 // 16
    for layer, n in enumerate(reads):
        # Subtract the eight descriptor words read by NICE. Keep X and W
        # headers, compressed data and biases. Each task has six mailbox writes.
        payload = n - 8
        if not (4 * 9 + 64 * 2 + 256 <= payload <= fixed):
            raise ValueError(f"{directory}, layer {layer}: invalid payload {payload}")
        yield fixed + mailbox, payload + mailbox, payload + mailbox + progress


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("streams", nargs="?", type=Path, default=Path("v4.3/vec/streams"))
    args = p.parse_args()
    print("dataset layer fixed compact compact_with_progress")
    for name, expected in [("worst", 76361), ("base", 85709)]:
        rows = list(counts(args.streams / name))
        for i, row in enumerate(rows):
            print(name, i, *row)
        fixed, compact, streamed = map(sum, zip(*rows))
        print(name, "total", fixed, compact, streamed, f"{1-streamed/fixed:.2%} saved")
        if fixed != 248904 or streamed != expected or streamed - compact != 204:
            raise SystemExit(f"{name}: totals differ from frozen P7 results")
