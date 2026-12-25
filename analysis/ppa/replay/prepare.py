"""Prepare a flat, 24-way bit-parallel simulation of post-repair Nangate45 gates.

Input vectors come from E203. Expected outputs are checked, never driven.
All Verilog names in the power copy are from the same Yosys JSON, with
simple instance names to make SAIF paths unambiguous.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from runpy import run_path
import sys

HERE = Path(__file__).resolve().parent
top = sys.argv[1]
inp = run_path(str(HERE.parent / 'activity.py'))['pins'][top]
outputs = {
    "kwt_nice_core": "nice_active nice_mem_holdup nice_req_ready nice_rsp_valid nice_rsp_rdat:32 nice_rsp_err nice_icb_cmd_valid nice_icb_cmd_read nice_icb_cmd_addr:32 nice_icb_cmd_wdata:32 nice_icb_cmd_size:2 nice_icb_rsp_ready",
    "kwt_system_ingress": "host_ready host_rsp host_err host_result:32 cpu_ready cpu_rsp cpu_err cpu_result:32 bus_valid bus_read bus_take bus_addr:32 bus_data:32 bus_mask:4",
    "kwt_shared_sram": "cmd_ready rsp_valid rsp_err rsp_rdata:32",
}
out = [(s.split(':')[0], int(s.split(':')[1]) if ':' in s else 1)
       for s in outputs[top].split()]
clk = 'nice_clk' if top == 'kwt_nice_core' else 'clk'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def liberty(path):
    """Use the pinned library's Boolean expressions, not gate-name guesses."""
    funcs = {}
    for section in re.split(r'(?m)^\s*cell\s*\(', path.read_text())[1:]:
        name = section.split(')', 1)[0].strip()
        pins = {}
        for part in re.split(r'(?m)^\s*pin\s*\(', section)[1:]:
            pin = part.split(')', 1)[0].strip()
            expr = re.search(r'\bfunction\s*:\s*"([^"]+)"', part)
            if expr:
                pins[pin] = expr[1]
        funcs[name] = pins
    return funcs


funcs = liberty(Path(sys.argv[2]))
design = json.loads(Path('gates.json').read_text())
mod = design['modules'][top]
# The OpenROAD writer uses implicit scalar zero_ / one_ nets. Restore
# constant drivers in both copies only after ruling out real drivers.
fixed = {}
for name, val in [('zero_', '0'), ('one_', '1')]:
    if name in mod['netnames']:
        bit, = mod['netnames'][name]['bits']
        if isinstance(bit, int):
            require(bit not in fixed, 'constant short')
            fixed[bit] = val
        else:
            require(bit == val, name)
if top == 'kwt_nice_core':
    # OpenROAD can omit a continuous assignment that drives only output
    # pins. Resolve the two undriven bits from the ICB master's RTL.
    src = HERE.parents[2] / 'soc/p8/rtl/kwt43_icb_master.sv'
    assert_size = re.findall(r"^\s*assign\s+cmd_size\s*=\s*2'b([01]{2})\s*;", src.read_text(), re.M)
    require(assert_size == ['10'], 'not a fixed 32-bit ICB transfer')
    pins = mod['ports']['nice_icb_cmd_size']['bits']
    print('ICB_SIZE', pins, assert_size, flush=True)
    require(len(pins)==2, 'ICB size port')
    for bit, val in zip(pins, reversed(assert_size[0])):
        if isinstance(bit, int):
            require(fixed.setdefault(bit, val) == val, 'inconsistent tie')
        else:
            require(bit == val, 'ICB width mismatch')
if fixed:
    print('IMPLICIT_CONSTANTS', fixed, flush=True)
    for cell in mod['cells'].values():
        for n, bits in cell['connections'].items():
            for i, b in enumerate(bits):
                if b in fixed:
                    require(cell['port_directions'][n]=='input', (n,b))
                    bits[i] = fixed[b]
    for group in ('netnames','ports'):
        for entry in mod[group].values():
            for i, b in enumerate(entry['bits']):
                if b in fixed:
                    require(entry.get('direction') != 'input', 'shorted input')
                    entry['bits'][i] = fixed[b]
ports = mod['ports']
require(set(ports) == {clk} | {n for n, _ in inp+out}, f'Unexpected ports {ports.keys()}')
clock = ports[clk]['bits'][0]
# Yosys reserves signal IDs 0/1 for constants in this simulation.
next_net = 2
for cell in mod['cells'].values():
    for bits in cell['connections'].values():
        for bit in bits:
            if isinstance(bit, int):
                next_net = max(next_net, bit+1)
for p in ports.values():
    for bit in p['bits']:
        if isinstance(bit, int):
            next_net = max(next_net, bit+1)


def signal(b):
    if isinstance(b, int):
        return b
    require(b in ('0', '1'), f'Unknown constant {b}')
    return int(b)


def dump_pins(handle, mapping):
    for name, bits in mapping.items():
        for i, bit in enumerate(bits):
            print(f'{name}[{i}]' if len(bits)>1 else name, signal(bit), file=handle)


# Report all defined cell pins, including complementary flop outputs left open.
gates, flops, memories, drivers = {}, [], [], {}
kinds = {}
cell_counts = Counter()
with open('pins.txt', 'w') as ph, open('io.txt','w') as io:
    print('> top', file=ph)
    dump_pins(ph, {n: v['bits'] for n, v in ports.items()})
    for names, direction in [(inp,'input'), (out,'output')]:
        for n, width in names:
            p = ports[n]
            require(p['direction'] == direction and len(p['bits']) == width, n)
            print(direction, n, width, *map(signal,p['bits']), file=io)
    for i, cell in enumerate(mod['cells'].values()):
        inst = f'g{i}'
        kind = cell['type']
        cell_counts[kind] += 1
        pin = dict(cell['connections'])
        outputs_here = funcs.get(kind, {})
        if kind.startswith('fakeram45_'):
            depth, width = map(int,kind.split('_')[1].split('x'))
            require(len(pin['rd_out']) == width and len(pin['addr_in']) == depth.bit_length()-1, kind)
            memories.append((depth, width, pin))
        else:
            require(outputs_here, f'Missing function {kind}')
            for n in outputs_here:
                if not pin.get(n):
                    pin[n] = [next_net]
                    next_net += 1
            require(all(len(v)==1 for v in pin.values()), kind)
            ids = {n:signal(b[0]) for n,b in pin.items()}
            if re.fullmatch(r'DFF[RS]*_X\d+', kind):
                flops.append((ids['CK'], ids['D'], ids.get('RN',1), ids.get('SN',1), ids['Q'], ids['QN']))
            else:
                for n, expression in outputs_here.items():
                    names = sorted(set(re.findall('[A-Za-z_][A-Za-z_0-9]*', expression)))
                    require(len(names)<=6 and re.fullmatch(r'[A-Za-z_0-9!&^|() ]+',expression),expression)
                    args = tuple(ids[k] for k in names)
                    expr = re.sub('[A-Za-z_][A-Za-z_0-9]*',
                                  lambda m: f'v[p[{names.index(m[0])+1}]]', expression).replace('!','~')
                    if not names:
                        require(expr in ('0','1'), expr)
                        expr = '0u' if expr=='0' else '~0u'
                    op = kinds.setdefault((expr,len(names)),len(kinds))
                    dst = ids[n]
                    require(dst not in gates and dst>1, (dst,kind))
                    gates[dst] = (op,args)
                    if kind.startswith(('BUF_','INV_','CLKBUF_')):
                        drivers[dst] = (args[0],kind.startswith('INV_'))
        print('>',inst,file=ph)
        dump_pins(ph,pin)
print('CELL_COUNTS', dict(sorted(cell_counts.items())),flush=True)

# Keep the exact cell types, port ordering, connectivity and top-level nets.
# Only instance names are replaced. Open Q/QN pins stay open in the power copy.
mod['cells'] = {f'g{i}': c for i,c in enumerate(mod['cells'].values())}
Path('named.json').write_text(json.dumps(design, separators=(',',':')))
del design, mod
clocks = {clock:False}


def phase(net):
    if net not in clocks:
        require(net in drivers, f'Unexpected gated clock {net}')
        src, invert = drivers[net]
        clocks[net] = phase(src) ^ invert
    return clocks[net]


pos, neg = [], []
sources = {0,1,clock}
for n,_ in inp:
    sources.update(ports[n]['bits'])
for ck, d, rn, sn, q, qn in flops:
    (neg if phase(ck) else pos).append((d,rn,sn,q,qn))
    sources.update([q,qn])
for depth, width, p in memories:
    require(not phase(p['clk'][0]), 'negative clock on SRAM')
    sources.update(p['rd_out'])
require(sources.isdisjoint(gates), 'multiple drivers')
floating = {n:[b for b in ports[n]['bits'] if signal(b) not in sources and signal(b) not in gates]
            for n,_ in out}
require(not any(floating.values()), f'Undriven outputs: {floating}')

# The falling edge needs only its transitive combinational fan-in. Evaluate
# the whole circuit once per rising edge. Group same-level gates by function.
levels = {b:0 for b in sources}
early = set()


def level(dst, falling=False):
    if falling and dst not in sources:
        early.add(dst)
    if dst not in levels:
        levels[dst] = 1+max((level(a,falling) for a in gates[dst][1]),default=0)
    return levels[dst]


for ff in neg:
    for bit in ff[:3]:
        level(bit,True)
for dst in gates:
    level(dst)
require(not (set(clocks) & {pin for dst,(_,args) in gates.items()
                            if dst not in clocks for pin in args}), 'clock used as data')


def schedule(dests, handle):
    groups = defaultdict(list)
    for dst in dests:
        op, args = gates[dst]
        groups[levels[dst],op].append((dst,*args))
    print(len(groups),file=handle)
    for k in sorted(groups):
        rows = groups[k]
        print(k[1],len(rows),len(rows[0]),file=handle)
        for row in rows:
            print(*row,file=handle)


with open('ops.inc','w') as f:
    for (expr,argc), op in kinds.items():
        print(f'case {op}: for (; p!=end; p+={argc+1}) v[p[0]]={expr}; break;',file=f)
with open('circuit.txt','w') as f:
    print(next_net, len(clocks), *clocks, file=f)
    for group in [pos,neg]:
        print(len(group), file=f)
        for row in group:
            print(*row, file=f)
    print(len(memories),file=f)
    for depth,width,p in memories:
        print(depth,width,*(signal(b) for n in ('ce_in','we_in','addr_in','wd_in','w_mask_in','rd_out')
                            for b in p[n]),file=f)
    schedule(early,f)
    schedule(gates,f)
print('CIRCUIT',top,'nets',next_net,'gates',len(gates),'falling cone',len(early),
      'rising flops',len(pos),'falling flops',len(neg),'macros',len(memories),flush=True)
