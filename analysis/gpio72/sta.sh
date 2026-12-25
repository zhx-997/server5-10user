#!/usr/bin/env bash
# Run from the repository root with the ORFS nangate45 platform directory.
set -euo pipefail
export PDK="$(realpath "${1:?nangate45 directory}")"
lib="$PDK/lib/NangateOpenCellLibrary_typical.lib"
out=build/gpio72-sta
mkdir -p "$out"
cp soc/p7/rtl/{kwt_e203_soc_top.v,kwt43_core.sv,kwt43_xram.sv,kwt43_wram.sv,kwt43_yram.sv} "$out/"
cp v4.3/rtl/kwt_nice_core.sv "$out/"
patch -d "$out" --batch --fuzz=0 -p1 < soc/gpio72/platform.patch
# No reuse of the P8.3 switching trace for a different circuit.
sed -e '/^source analysis\/ppa\/annotate.tcl/d' -e '/^report_power /d' -e '/^set_power_activity /d' analysis/ppa/timing.tcl > "$out/timing.tcl"
printf 'set_driving_cell BUF_X1\nset_load 3.898\n' > "$out/abc.constr"
top=kwt_nice_core
export TOP="$top" RUN="$out/$top"
mkdir -p "$RUN"
params="chparam -set MEM_BASE 32'hA0000000 -set MEM_BYTES 524288 kwt_nice_core;"
retop="rename -top kwt_nice_core;"
files="soc/gpio72/dma.sv"
while read -r rel || [[ -n "$rel" ]]; do
  name="${rel##*/}"
  [[ -n "$name" && "$name" != kwt_rice_pack.sv ]] || continue
  if [[ -f "$out/$name" ]]; then files+=" $out/$name"
  elif [[ -f "soc/p8/rtl/$name" ]]; then files+=" soc/p8/rtl/$name"
  elif [[ -f "soc/p7/rtl/$name" ]]; then files+=" soc/p7/rtl/$name"
  else files+=" v4.3/$rel"; fi
done < v4.3/rtl.f
echo "PPA_BEGIN $top"
yosys -ql "$RUN/synthesis.log" -p "
  read_liberty -lib $lib;
  read_verilog -sv -DSYNTHESIS analysis/ppa/memory.sv $files;
  $params hierarchy -check -top $top; $retop
  synth -top $top -noabc; check -assert;
  dfflibmap -liberty $lib;
  abc -D 6000 -constr $out/abc.constr -liberty $lib;
  flatten; clean; check -assert;
  splitnets; clean;
  stat -liberty $lib;
  write_verilog -noattr -noexpr -nohex -simple-lhs $RUN/mapped.v" ||
  { tail -40 "$RUN/synthesis.log"; exit 1; }
grep -E 'Chip area|fakeram45_.*x32 +[0-9]+$' "$RUN/synthesis.log" | tail -5
openroad -no_init -no_splash -exit "$out/timing.tcl" > "$RUN/sta.log" 2>&1 ||
  { tail -70 "$RUN/sta.log"; exit 1; }
awk '/^PPA_REPORT/{p=1}p{print}/^END_REPORT/{p=0}' "$RUN/sta.log" | tee "$RUN/summary.rpt"
awk '/^BEFORE_REPAIR/{p=1}p{print}/^END_BEFORE/{p=0}' "$RUN/sta.log"
echo "ELECTRICAL_ISSUES $(awk '/VIOLATED/{n++}END{print n+0}' "$RUN/electrical.rpt")"
echo "CHECK_SETUP_LINES $(wc -l < "$RUN/coverage.rpt")"
head -8 "$RUN/coverage.rpt"
head -12 "$RUN/electrical.rpt"
for mode in max min; do
  grep -E 'Startpoint:|Endpoint:|slack \(' "$RUN/$mode.rpt"
done
grep 'Chip area' "$RUN/synthesis.log" | tail -1
echo "PPA_END $top"
test ! -s "$RUN/coverage.rpt"
if grep -q VIOLATED "$RUN/electrical.rpt" "$RUN/max.rpt" "$RUN/min.rpt"; then exit 1; fi
