#!/usr/bin/env bash
set -euo pipefail
dir="$(realpath analysis/ppa/replay)"
export PDK="$(realpath orfs/flow/platforms/nangate45)"
export TOP="${2:?top}"
lib="$PDK/lib/NangateOpenCellLibrary_typical.lib"
out="build/replay/$1-$TOP"
mkdir -p "$out"
cd "$out"
case "${3:?prepare or measure}" in
prepare)
    (cd ../../netlists && sha256sum -c netlists.sha256)
    yosys -ql parse.log -p "
      read_liberty -lib $lib
      read_verilog -lib -sv $dir/../memory.sv
      read_verilog ../../netlists/$TOP.v
      hierarchy -check -top $TOP
      write_json gates.json" || { tail -40 parse.log; exit 1; }
    python3 "$dir/prepare.py" "$TOP" "$lib"
    yosys -ql names.log -p "
      read_json named.json
      hierarchy -check -top $TOP
      write_verilog -noattr -noexpr -nohex -simple-lhs named.v" || { tail -40 names.log; exit 1; }
    g++ -std=c++20 -O3 -march=native -I. "$dir/sim.cpp" -o sim
    ;;
measure)
    (cd ../../vectors && sha256sum -c inputs.sha256)
    ln -sf ../../vectors/samples/*.samples .
    PYTHONPATH="$dir/../../fc1" python3 - <<'PY' > lengths.txt
from pathlib import Path
from compare import parse, HERE
data = parse(Path("../../vectors/packed.log"))
if data != parse(HERE/"p83.log"):
    raise ValueError("trace duration or traffic mismatch")
print(*(length for group in ("worst","base") for length in data[group][0]))
PY
    head -3 "worst-$TOP.samples"
    head -3 "worst-${TOP}_out.samples"
    time ./sim "$TOP" | tee simulation.rpt
    python3 "$dir/saif.py" "$TOP" | tee counts.rpt
    openroad -no_init -no_splash -exit "$dir/power.tcl" > power.rpt 2>&1 ||
        { tail -45 power.rpt; exit 1; }
    tail -25 power.rpt
    head -15 coverage.rpt
    if grep -q 'STA-2402' power.rpt; then exit 1; fi
    grep -Eq '^unannotated +0 *$' coverage.rpt
    grep -Eq '^saif +[1-9][0-9]* *$' coverage.rpt
    python3 "$dir/check.py" "$1" "$TOP" | tee result.rpt
    ;;
*) exit 2 ;;
esac
