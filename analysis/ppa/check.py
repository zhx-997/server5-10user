import json
import math
from pathlib import Path
import re
import sys


def extract(report, expr):
    results=re.findall(expr,report,re.MULTILINE)
    if len(results)!=1:
        raise ValueError(f"Expected exactly one {expr!r}, got {len(results)}")
    return results[0]


def metrics(root, block):
    path=root/block
    rpt=(path/"summary.rpt").read_text()
    if f"PPA_REPORT {block}" not in rpt or "Power (Watts)" not in rpt:
        raise ValueError(f"Invalid report for {block}")
    electrical=(path/"electrical.rpt").read_text()
    coverage=(path/"coverage.rpt").read_text()
    area=float(extract(rpt,r"^Design area\s+([0-9.]+) um\^2"))
    power=[float(v) for v in extract(rpt,r"^Total\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)")]
    if not math.isclose(sum(power[:3]),power[-1],rel_tol=0.00001) or min(power)<0 or area<=0:
        raise ValueError(f"Bad area or power in {block}")
    a,b=map(int,extract(rpt,r"^ACTIVITY_PINS (\d+) / (\d+)"))
    if a!=b or a==0:
        raise ValueError("Missing primary input annotation")
    result={"area_um2":area,"power_mw":round(1000*power[-1],6),
            "switching_mw":1000*power[1],"leakage_mw":1000*power[2],
            "internal_mw":1000*power[0],"annotated_inputs":a,
            "slew_or_load_violations":electrical.count("(VIOLATED)"),
            "setup_diagnostics":bool(coverage.strip()),
            "propagation_warning":"STA-2402" in (path/"sta.log").read_text()}
    for test in ("max","min"):
        result[f"slack_{test}_ns"]=float(extract(rpt,rf"^worst slack {test} (\S+)"))
        result[f"tns_{test}_ns"]=float(extract(rpt,rf"^tns {test} (\S+)"))
    return result


if __name__=="__main__":
    folder=Path(sys.argv[1])
    result={k:metrics(folder,k) for k in ("kwt_nice_core","kwt_system_ingress","kwt_shared_sram")}
    result["core_plus_ingress_mm2"]=sum(result[k]["area_um2"] for k in
                                           ("kwt_nice_core","kwt_system_ingress"))/1e6
    print(json.dumps(result,indent=2,allow_nan=False))
