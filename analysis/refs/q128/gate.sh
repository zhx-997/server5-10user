set -euo pipefail
repo=$(realpath "$1")
soc=$(realpath "$2")
out=$(realpath -m "$3")
test "$(git -C "$repo" rev-parse HEAD)" = 4840d2610182dcf552ccfa6fa77e867e36b3d121
src="$repo/projects/ffn1/reference_sleep/cases/reference_sleep"
script="$PWD/analysis/refs/q128"
common="$PWD/physical/stream72"
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TEMP="$out/scratch" TMP="$out/scratch"
export MAKEFLAGS=--jobserver-style=pipe
export SOC_DB="$soc/buffered.odb"
test -s "$SOC_DB"
test -s "$soc/hierarchical.v"
test ! -e "$out/events.saif"
lib="$PDK/lib/NangateOpenCellLibrary_typical.lib"
ulimit -c 0
yosys -ql "$out/cells.log" -p "read_liberty -ignore_miss_func -ignore_miss_data_latch $lib; write_verilog -noattr $out/cells.v"
cd "$src"
sha256sum "$soc/hierarchical.v" output/firmware/kwt.hex | cut -d' ' -f1 >"$out/identities.txt"
verilator -O1 --cc --exe --timing --assert --timescale 1ns/1fs --trace-saif --trace-underscore \
  --trace-max-array 32 --trace-max-width 1024 --output-split 14000 --output-split-ctrace 6000 \
  --Mdir "$out/obj" --top-module q128_probe -j 1 -I"$out" -I"$common" \
  -Irtl -Ioutput/firmware -Itests -DKWT_GATE_LEVEL_POWER -DDISABLE_SV_ASSERTION \
  -Wno-fatal -Wno-WIDTH -Wno-TIMESCALEMOD -Wno-PINMISSING \
  "$script/probe.sv" tests/tb_soc_power.sv "$common/gate_cells.sv" \
  "$soc/hierarchical.v" "$script/activity.cpp"
make -C "$out/obj" -f Vq128_probe.mk -j 2
export ACTIVITY="$out/events.saif" POWER_DIR="$out/pins"
Q128_SAIF="$ACTIVITY" "$out/obj/Vq128_probe" +tasks=12 +continuous +profile +host_continuous +fast_checks \
  > "$out/tasks.log" 2>&1
grep '^SOC_PASS tasks=12 ' "$out/tasks.log"
grep '^Q128_SAIF tasks=12 ' "$out/tasks.log"
openroad -no_init -no_splash -threads 2 -exit "$common/audit_pins.tcl" > "$out/power.log" 2>&1
tail -4 "$out/power.log"
