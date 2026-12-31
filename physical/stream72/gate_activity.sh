set -euo pipefail
soc=$(realpath "$1")
export PDK="$(realpath "$2")"
fw=$(realpath "$3")
vectors=$(realpath "$4")
out=$(realpath -m "$5")
audio=$(realpath "$6")
ack=${7:-commit}
rows=${8:-4}
[[ $ack == commit || $ack == registered ]]
flags=()
if [[ ${STREAM24:-0} != 0 ]]; then
  [[ $ack == commit && ( $rows == 4 || $rows == 5 ) ]]
  [[ $STREAM24 == 14 || $STREAM24 == 16 ]]
  flags=(-DFC1_STREAM24 "-DFC1_BITS=$STREAM24")
else
  [[ $rows == 2 || $rows == 4 || $rows == 8 ]]
fi
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TEMP="$out/scratch" TMP="$out/scratch"
export MAKEFLAGS=--jobserver-style=pipe
export SOC_DB="$soc/buffered.odb"
test -s "$soc/hierarchical.v"
test -s "$fw"
for folder in "$vectors/worst" "$vectors/base" "$audio"; do
  for index in {00..11}; do
    for part in x w b y; do
      test -s "$folder/layer${index}_$part.hex"
    done
  done
done
lib="$PDK/lib/NangateOpenCellLibrary_typical.lib"
yosys -ql "$out/cells.log" -p "read_liberty -ignore_miss_func -ignore_miss_data_latch $lib; write_verilog -noattr $out/cells.v"
verilator -O1 --cc --exe --timing --assert --timescale 1ns/1fs --trace-saif --trace-underscore \
  --trace-max-array 32 --trace-max-width 1024 --output-split 14000 --output-split-ctrace 6000 \
  --Mdir "$out/obj" --top-module stream_tb -j 1 -I"$out" -Iphysical/stream72 \
  -Wno-fatal -Wno-WIDTH -Wno-TIMESCALEMOD -Wno-PINMISSING -DFC1_MAPPED -DFC1_ROWS="$rows" "${flags[@]}" \
  soc/stream72/tb/stream_tb.sv physical/stream72/gate_cells.sv "$soc/hierarchical.v" \
  "$PWD/physical/stream72/activity.cpp"
make -C "$out/obj" -f Vstream_tb.mk -j 2
if [[ ${BUILD_ONLY:-0} == 1 ]]; then
  test -x "$out/obj/Vstream_tb"
  exit 0
fi
exec bash physical/stream72/capture.sh "$out/obj/Vstream_tb" "$fw" \
  "$vectors" "$audio" "$out" "$ack" "$rows" 3
