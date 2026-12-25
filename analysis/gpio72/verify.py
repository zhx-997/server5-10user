"""Replay the arithmetic and coverage checks for the archived full-system jobs."""
from pathlib import Path
import re
from collections import defaultdict

here = Path(__file__).resolve().parent
log = (here/'results.log').read_text()
previous = (here.parent/'fc1/p83.log').read_text()
modes = {2:'padded', 0:'compact', 1:'ack32', 3:'frame'}
suites = ['worst','base']
totals = defaultdict(list)

def fields(line):
    return {k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',line)}

assert 'MACRO_PASS X=8x1024x16 W=32x128x16 Y=32x128x16 macros=72 bytes=32768' in log
assert 'BAD_CHECK_REJECTED' in log
assert 'DMA_STALL_PASS cases=9' in log
assert 'ELECTRICAL_ISSUES 0' in log and 'CHECK_SETUP_LINES 0' in log
for suite in suites:
    fixed = re.findall(rf'^FIXED_X suite={suite} layer=(\d+) nrmse_pct=([0-9.]+)$',log,re.M)
    assert [int(i) for i,_ in fixed]==list(range(12))
    assert max(float(x) for _,x in fixed)<=3.0
assert log.count('GPIO_PASS ')==8
assert log.count('GPIO_TASK ')==96
print('suite   variant   payload   acks    load  dispatch  FC1+write    total   task/s')
for suite in suites:
    p83 = previous.split('Testing '+suite+'\n')[1].split('Testing ')[0]
    accum = [int(x) for x in re.findall(r'cumulative_load=(\d+)',p83)]
    assert len(accum)==12
    # The old source also wrote 17 progress words and six mailbox words per task.
    payload = [a-b-23 for a,b in zip(accum,[0]+accum)]
    core = {}
    for mode,label in modes.items():
        section = log.split(f'BEGIN {suite} {mode} ')[1].split('END')[0]
        tasks = [fields(line) for line in section.splitlines() if line.startswith('GPIO_TASK ')]
        summary, = [fields(line) for line in section.splitlines() if line.startswith('GPIO_PASS ')]
        assert [t['layer'] for t in tasks]==list(range(12))
        for i,t in enumerate(tasks):
            assert t['mode']==mode and t['writes']==12672
            n = t['words']
            assert n==(20736 if mode==2 else payload[i])
            assert t['reads']==payload[i]+8
            assert t['acks']=={0:n,1:(n+31)//32,2:n,3:1}[mode]
            assert t['cycles']==t['load']+t['dispatch']+t['compute']
            assert t['load']>=13*n and t['dispatch']>0 and t['compute']>0
            assert t['load']>=13*n+7*t['acks']
        overhead = {t['load']-13*t['words']-7*t['acks'] for t in tasks}
        assert len(overhead)==1 and 0 < min(overhead) < 100
        for i,t in enumerate(tasks):
            assert core.setdefault(i,t['compute'])==t['compute']
        assert summary['tasks']==len(tasks)
        def total(field):
            return sum(t[field] for t in tasks)
        for k in ('cycles','words','load'):
            assert total(k)==summary[k]
        vals = [total(k) for k in ('words','acks','load','dispatch','compute','cycles')]
        print(f'{suite:7s} {label:8s}',*(f'{v:8d}' for v in vals),f'{1.8e9/vals[-1]:8.2f}')
        totals[mode].append(vals)
    assert totals[3][-1][-1]<totals[1][-1][-1]<totals[0][-1][-1]<totals[2][-1][-1]
for m,rows in totals.items():
    vals = [sum(x) for x in zip(*rows)]
    print(f'pooled  {modes[m]:8s}',*(f'{v:8d}' for v in vals),f'{3.6e9/vals[-1]:8.2f}')
    if m==3:
        print('Idealized bound for unchanged transport and FC1, all framing removed',
              f'{3.6e9/(vals[0]*13+vals[4]):.2f} tasks/s')
print('GPIO72_ARCHIVE_PASS modes=4 tasks=96 raw_writes=1216512')
