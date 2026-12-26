set -euo pipefail
soc=$(realpath "$1")
export PDK="$(realpath "$2")"
fw=$(realpath "$3")
vectors=$(realpath "$4")
out=$(realpath -m "$5")
audio=$(realpath "$6")
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TEMP="$out/scratch" TMP="$out/scratch"
export MAKEFLAGS=--jobserver-style=pipe
export SOC_DB="$soc/buffered.odb"
lib="$PDK/lib/NangateOpenCellLibrary_typical.lib"
yosys -ql "$out/cells.log" -p "read_liberty -ignore_miss_func -ignore_miss_data_latch $lib; write_verilog -noattr $out/cells.v"
verilator -O1 --cc --exe --timing --assert --timescale 1ns/1fs --trace-saif --trace-underscore \
  --trace-max-array 32 --trace-max-width 1024 --output-split 14000 --output-split-ctrace 6000 \
  --Mdir "$out/obj" --top-module stream_tb -j 1 -I"$out" -Iphysical/stream72 \
  -Wno-fatal -Wno-WIDTH -Wno-TIMESCALEMOD -Wno-PINMISSING -DFC1_MAPPED -DFC1_ROWS=4 \
  soc/stream72/tb/stream_tb.sv physical/stream72/gate_cells.sv "$soc/hierarchical.v" \
  "$PWD/physical/stream72/activity.cpp"
make -C "$out/obj" -f Vstream_tb.mk -j 3
for suite in worst base audio; do
  dir="$vectors/$suite"
  if [[ $suite == audio ]]; then dir="$audio"; fi
  export FC1_SAIF="$out/$suite.saif"
  "$out/obj/Vstream_tb" +VEC="$dir" +FW="$fw" +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12 \
    | tee "$out/$suite.log"
  grep -q '^STREAM_PASS tasks=12 ' "$out/$suite.log"
  grep -q '^FC1_SAIF tasks=12 ' "$out/$suite.log"
  export POWER_DIR="$out/$suite" ACTIVITY="$FC1_SAIF"
  openroad -no_init -no_splash -threads 2 -exit physical/stream72/power.tcl \
    | tee "$out/$suite.power.log"
done
python3 -B analysis/stream72/check_gate.py "$out/worst.log" "$out/base.log"
