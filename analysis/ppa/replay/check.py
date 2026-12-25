"""Reject changes of design area, partial annotation or bad units."""
from pathlib import Path
import json
import math
import re
import sys

variant, top = sys.argv[1:]
metrics = json.loads(Path('../../netlists/metrics.rpt').read_text())[top]
log = Path('power.rpt').read_text()


def one(expr, source=log):
    hits = re.findall(expr, source, re.M)
    if len(hits) != 1:
        raise ValueError(f"{expr} matched {len(hits)} times")
    return hits[0]


area = int(one(r'^Design area\s+(\d+) um\^2'))
if area != metrics["area_um2"]:
    raise ValueError(f"Mapped area changed {area} vs {metrics['area_um2']}")
coverage = Path('coverage.rpt').read_text()
pins = int(one(r'^saif\s+(\d+)',coverage))
if 'STA-2402' in log or int(one(r'^unannotated\s+(\d+)',coverage)) or not pins:
    raise ValueError('Incomplete SAIF coverage')
power = [float(x)*1000 for x in one(r'^Total\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)')]
if ('Power (Watts)' not in log or min(power)<0 or not all(map(math.isfinite,power))
        or not math.isclose(sum(power[:3]), power[3], rel_tol=1e-6) or power[3]<=0):
    raise ValueError('Bad power split or units')
print('GATE_RESULT',json.dumps(dict(variant=variant,top=top,area_um2=area,
      pins=pins,internal_mw=power[0],switching_mw=power[1],leakage_mw=power[2],
      total_mw=power[3],energy_uj=power[3]*3181541/(24*150000))))
