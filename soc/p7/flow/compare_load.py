import argparse
import hashlib
import json
from pathlib import Path

# 从冻结向量计算装载器写入字数。需要实际整机日志才计算周期和吞吐。
root = Path(__file__).resolve().parents[3]
parser = argparse.ArgumentParser()
parser.add_argument('--accel', type=Path, default=root / 'v4.3')
parser.add_argument('--soc', type=Path, help='run_p1_verification.py 生成的 performance_comparison.json')
args = parser.parse_args()
manifest = json.loads((args.accel / 'py/stream_manifest.json').read_bytes())


def words(label, name):
    key = 'streams/' + label + '/' + name + '.hex'
    raw = (args.accel / 'vec' / key).read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest[key]:
        raise ValueError('向量校验失败 ' + key)
    return [int(x, 16) for x in raw.splitlines()]


def traffic(label):
    read_counts = words(label, 'reads')
    write_counts = words(label, 'writes')
    compact = 0
    for layer in range(12):
        stem = 'layer%02d_' % layer
        x = words(label, stem + 'x')
        w = words(label, stem + 'w')
        b = words(label, stem + 'b')
        if (len(x), len(w), len(b)) != (4096, 16384, 256):
            raise ValueError(stem + '槽大小错误')
        if any(n < 1 or n > 1000 for n in x[::1024]) or any(n < 1 or n > 160 for n in w[::256]):
            raise ValueError(stem + '长度错误')
        payload = sum(x[::1024]) + 4*9 + sum(w[::256]) + 64*2 + len(b)
        if payload + 8 != read_counts[layer]:
            raise ValueError(stem + '数据字数与 NICE 读取量不一致')
        compact += payload + 6 + 17
    serial = 12 * (4096 + 16384 + 256 + 6)
    print('%s loader writes %d -> %d (-%.2f%%), Y words %d' %
          (label, serial, compact, 100*(1-compact/serial), sum(write_counts)))
    return read_counts, write_counts


traffic('base')
reads, writes = traffic('worst')
if args.soc:
    runs = json.loads(args.soc.read_bytes())
    candidates = set(runs) - {'p5', 'serial'}
    if len(candidates) != 1:
        raise ValueError('需要一份串行和一份流式候选记录')
    for key in ('serial', candidates.pop()):
        rows = runs[key]
        if [r['layer'] for r in rows] != list(range(12)):
            raise ValueError('层覆盖不完整 ' + key)
        for i, row in enumerate(rows):
            if (row['read_commands'], row['write_commands'], row['checked_words']) != (reads[i], writes[i], writes[i]):
                raise ValueError('事务数或输出字数不符 ' + key)
            if not 0 < row['nice_cycles'] <= row['workload_cycles']:
                raise ValueError('计时窗口错误 ' + key)
        total = sum(r['workload_cycles'] for r in rows)
        print('%s cycles %d, %.2f tasks/s @ 150 MHz' % (key, total, 12*150000000/total))
