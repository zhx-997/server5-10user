set -euo pipefail
repo=$(realpath "$1")
rtl=$(realpath "$2")
out=$(realpath -m "$3")
test "$(git -C "$repo" rev-parse HEAD)" = c95f59e2cee6b38d868c2ac205c1ec831e48bd64
test -z "$(git -C "$repo" status --porcelain -- project04)"
test -x "$rtl/sim"
test -s "$rtl/fw.hex"
test ! -e "$out"
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TMP="$out/scratch" TEMP="$out/scratch"
export OPENBLAS_NUM_THREADS=1
ulimit -c 0
src="$repo/project04"
base="$PWD/analysis/refs/finals30248"
python3 -B "$base/inputs.py" "$src" "$out/stream"
iverilog -g2012 -s engine_continuous_tb -o "$out/engine.vvp" \
  physical/stream72/models.sv analysis/refs/q128/memory.sv "$src"/hardware/rtl/*.sv \
  "$src/verification/engine_continuous_tb.sv" >"$out/compile.log" 2>&1
(cd "$src/verification/vectors" && stdbuf -oL vvp "$out/engine.vvp" > "$out/engine.log" 2>&1)
grep '^PASS CONTINUOUS14 FULL ENGINE VALUES 354816$' "$out/engine.log"
sha256sum "$rtl/stream.bin" | cut -d' ' -f1 > "$out/firmware.sha256"
"$rtl/sim" +VEC="$out/stream" +FW="$rtl/fw.hex" +FIRST=0 +LAYERS=12 +MODE=3 +PERIOD=3 \
  >"$out/stream24.log" 2>&1
grep '^STREAM_PASS tasks=12 ' "$out/stream24.log"
