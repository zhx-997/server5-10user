set -euo pipefail
netlist=$(realpath "$1")
kit=$(realpath "$2")
fw=$(realpath "$3")
vectors=$(realpath "$4")
out=$(realpath -m "$5")
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TEMP="$out/scratch" TMP="$out/scratch"
export MAKEFLAGS=--jobserver-style=pipe
lib="$kit/lib/NangateOpenCellLibrary_typical.lib"
yosys -ql "$out/cells.log" -p "read_liberty -ignore_miss_func -ignore_miss_data_latch $lib; write_verilog -noattr $out/cells.v"
verilator --cc --main --exe --assert --timing --timescale 1ns/1fs --hierarchical \
    --hierarchical-threads 1 -O1 --output-split 12000 -j 1 --top-module stream_tb \
    -Wno-WIDTH -Wno-TIMESCALEMOD -Wno-PINMISSING -Wno-fatal -DFC1_ROWS=4 -DFC1_MAPPED \
    --Mdir "$out/obj" physical/stream72/gates.vlt soc/stream72/tb/stream_tb.sv \
    physical/stream72/models.sv "$out/cells.v" "$netlist"
make -C "$out/obj" -j 3 -f Vstream_tb_hier.mk hier_build
for suite in worst base; do
    "$out/obj/Vstream_tb" +VEC="$vectors/$suite" +FW="$fw" +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12 \
       | tee "$out/$suite.log"
    grep -q '^STREAM_PASS tasks=12 ' "$out/$suite.log"
done
python3 -B analysis/stream72/check_gate.py "$out/worst.log" "$out/base.log" --write-ack "${6:-commit}"
