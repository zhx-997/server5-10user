import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parent
base = (root / "results" / "profile_base_full.log").read_text(encoding="utf-8", errors="replace")
opt = (root / "results" / "profile_opt_full.log").read_text(encoding="utf-8", errors="replace")
pat = re.compile(r"PROFILE layer=(\d+) cycles=(\d+) core_cycles=(\d+) x_start=(\d+) first_start=(\d+) next=(\d+) prev=(\d+) join=(\d+) last=(\d+) done=(\d+)")
mat = re.compile(r"MATRIX layer=(\d+) reads=(\d+) writes=(\d+)")
b = {int(m.group(1)): tuple(map(int, m.groups()[1:])) for m in pat.finditer(base)}
o = {int(m.group(1)): tuple(map(int, m.groups()[1:])) for m in pat.finditer(opt)}
bm = {int(m.group(1)): tuple(map(int, m.groups()[1:])) for m in mat.finditer(base)}
om = {int(m.group(1)): tuple(map(int, m.groups()[1:])) for m in mat.finditer(opt)}
print("layer base_cycles opt_cycles delta_pct base_core opt_core core_delta_pct reads/writes_match")
tc_b = tc_o = cc_b = cc_o = 0
for l in sorted(set(b) & set(o)):
    d = (o[l][0] - b[l][0]) / b[l][0] * 100
    dc = (o[l][1] - b[l][1]) / b[l][1] * 100
    ok = bm.get(l) == om.get(l)
    print(f"{l} {b[l][0]} {o[l][0]} {d:.2f}% {b[l][1]} {o[l][1]} {dc:.2f}% {ok}")
    tc_b += b[l][0]; tc_o += o[l][0]; cc_b += b[l][1]; cc_o += o[l][1]
print(f"paired_layers={len(set(b)&set(o))} base_cycles={tc_b} opt_cycles={tc_o} delta={(tc_o-tc_b)/tc_b*100:.2f}%")
print(f"base_core={cc_b} opt_core={cc_o} delta={(cc_o-cc_b)/cc_b*100:.2f}%")
print("base_pass", "STREAM_MATRIX_PASS" in base, "opt_pass", "STREAM_MATRIX_PASS" in opt)
