set -euo pipefail
out=$(realpath -m "$1")
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TMP="$out/scratch" TEMP="$out/scratch"
for config in 11-14 12-14 13-14 13-16; do
  name="$out/lane-$config.vvp"
  iverilog -g2012 -s lane_tb -Plane_tb.WB="${config%-*}" -Plane_tb.BITS="${config#*-}" \
    -o "$name" soc/stream24/rtl/stream24_array.sv soc/stream24/tb/lane_tb.sv
  vvp "$name"
done
