"""Write SAIF from settled gate samples, checking each measured primary pin."""
import csv
from pathlib import Path
import sys

top = sys.argv[1]
n = 3_181_541
duration = round(n*1e9/150)  # femtoseconds, 150 MHz
root = Path(__file__).resolve().parents[1]
with (root/'activity'/f'{top}.csv').open() as f:
    expected = {r['port']:(int(r['high']),int(r['edges'])) for r in csv.DictReader(f)}
pins = len(expected)
clocks = set(map(int,Path('clock.txt').read_text().split()))
counts = [tuple(map(int,row.split())) for row in Path('counts.txt').read_text().splitlines()]
records = []
for bit,(high,edges) in enumerate(counts):
    if not (0<=high<=n and 0<=edges<=n-24 and edges<=2*min(high,n-high)):
        raise ValueError(f'invalid sample counts {bit} {high} {edges}')
    if bit in clocks:
        t1 = duration//2
        edges = n*2
    else:
        t1 = round(duration*high/n)
    records.append(f' (T0 {duration-t1}) (T1 {t1}) (TX 0) (TC {edges}))\n')

total = 0
with open('activity.saif','w') as f, open('pins.txt') as src:
    f.write(f'(SAIFILE (SAIFVERSION "2.0") (DIRECTION "backward") (DIVIDER /)\n'
            f'(TIMESCALE 1 fs) (DURATION {duration})\n(INSTANCE dut\n')
    inst = None
    for line in src:
        name,value = line.split()
        if name=='>':
            if inst is not None:
                f.write(')\n' if inst=='top' else '))\n')
            inst=value
            f.write('(NET\n' if inst=='top' else f'(INSTANCE {inst} (NET\n')
            continue
        bit = int(value)
        if inst=='top' and name in expected:
            ref = expected.pop(name)
            if counts[bit] != ref:
                raise ValueError(f'{name}: expected {ref} got {counts[bit]}')
        f.write('('+name+records[bit])
        total += 1
    f.write('))))\n')
if expected:
    raise ValueError(f'unmatched inputs {expected}')
print(f'SAIF_CHECK {top} primary_inputs={pins} records={total} clocks={len(clocks)} duration_fs={duration}')
