#!/usr/bin/env bash
set -euo pipefail
dir=analysis/ppa/lane
case "${1:-current}" in
  p82) rtl=v4.3/rtl/kwt_mul16_pipe.sv ;;
  current) rtl=soc/p8/rtl/kwt_mul16_pipe.sv ;;
  *) exit 1 ;;
esac
out=build/lane
export LIB=$PWD/orfs/flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib
mkdir -p "$out"
python3 "$dir/stimulus.py" > "$out/pairs.hex"
test "$(wc -l < "$out/pairs.hex")" -eq 6144
sha256sum "$out/pairs.hex" "$rtl"
yosys -ql "$out/map.log" -p "
    read_liberty -lib $LIB;
    read_verilog -sv -DSYNTHESIS $rtl $dir/align.v;
    hierarchy -check -top aligned;
    synth -top aligned -flatten -noabc;
    dfflibmap -liberty $LIB;
    abc -liberty $LIB -D 6000;
    clean; check -assert; stat -liberty $LIB;
    write_verilog -noattr -noexpr -simple-lhs $out/mapped.v"
grep 'Chip area' "$out/map.log"
yosys -ql "$out/cells.log" -p "read_liberty -ignore_miss_func $LIB; write_verilog -noattr $out/cells.v"
iverilog -g2012 -s tb -o "$out/gate" "$out/cells.v" "$out/mapped.v" "$dir/tb.sv"
(cd "$out" && vvp gate)
openroad -no_init -no_splash -exit "$dir/power.tcl" | tee "$out/power.rpt"
grep -Eq '^unannotated +0 * '^vcd +[1-9][0-9]{3,}' "$out/power.rpt"
if grep -q STA-2402 "$out/power.rpt"; then exit 1; fi
 "$out/power.rpt"
grep -Eiq '^vcd +[1-9][0-9]{3,}' "$out/power.rpt"
if grep -q STA-2402 "$out/power.rpt"; then exit 1; fi
