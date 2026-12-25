#!/usr/bin/env bash
# Run from the repository root with the ORFS nangate45 platform directory.
set -euo pipefail
export PDK="$(realpath "${1:?nangate45 directory}")"
lib="$PDK/lib/NangateOpenCellLibrary_typical.lib"
export PACKED_SRAM=0
out=build/ppa
case "${2:-}" in
  "") ;;
  --packed-sram) export PACKED_SRAM=1; out=build/ppa-packed ;;
  *) echo "Unrecognized mapping: $2" >&2; exit 2 ;;
esac
mkdir -p "$out"
cp soc/p7/rtl/kwt43_core.sv "$out/"
awk '/^--- a\// { take = ($2 == "a/kwt43_core.sv") } take' soc/p8/integration.patch |
  patch -d "$out" --batch --fuzz=0 -p1
grep -q 'output_keys()' "$out/kwt43_core.sv"
printf 'set_driving_cell BUF_X1\nset_load 3.898\n' > "$out/abc.constr"
for top in kwt_system_ingress kwt_shared_sram kwt_nice_core; do
  export TOP="$top" RUN="$out/$top"
  mkdir -p "$RUN"
  params=""
  retop=""
  case "$top" in
    kwt_system_ingress) files="soc/p8/rtl/kwt_panel_release.sv soc/p8/rtl/$top.sv" ;;
    kwt_shared_sram) files="soc/p8/rtl/$top.sv" ;;
    kwt_nice_core)
      params="chparam -set MEM_BASE 32'hA0000000 -set MEM_BYTES 524288 kwt_nice_core;"
      retop="rename -top kwt_nice_core;"
      files=""
      if [[ "$PACKED_SRAM" == 1 ]]; then files="analysis/ppa/packed/banks.sv"; fi
      while read -r rel || [[ -n "$rel" ]]; do
        name="${rel##*/}"
        [[ -n "$name" && "$name" != kwt_rice_pack.sv ]] || continue
        if [[ "$PACKED_SRAM" == 1 && "$name" =~ ^kwt43_[xwy]ram\.sv$ ]]; then continue; fi
        if [[ "$name" == kwt43_core.sv ]]; then files+=" $out/kwt43_core.sv"
        elif [[ -f "soc/p8/rtl/$name" ]]; then files+=" soc/p8/rtl/$name"
        elif [[ -f "soc/p7/rtl/$name" ]]; then files+=" soc/p7/rtl/$name"
        else files+=" v4.3/$rel"; fi
      done < v4.3/rtl.f ;;
  esac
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
  grep -E 'Chip area|fakeram45_.*x(32|64) +[0-9]+$' "$RUN/synthesis.log" | tail -5
  if [[ "$PACKED_SRAM" == 1 && "$top" == kwt_nice_core ]]; then
    python3 analysis/ppa/packed/count.py "$RUN/mapped.v" "$PDK/lib"
  fi
  openroad -no_init -no_splash -exit analysis/ppa/timing.tcl > "$RUN/sta.log" 2>&1 ||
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
done
python3 analysis/ppa/check.py "$out" | tee "$out/metrics.rpt"
