set -euo pipefail
rtl=$(realpath "$1")
vectors=$(realpath "$2")
out=$(realpath -m "$3")
test -s "$vectors/scales.npy"
test -x "$rtl/sim"
test -s "$rtl/fw.hex"
test ! -e "$out"
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TMP="$out/scratch" TEMP="$out/scratch"
ulimit -c 0
sha256sum "$rtl/sim" "$rtl/stream.bin" "$rtl/fw.hex" "$vectors/scales.npy" \
  | cut -d' ' -f1 >"$out/identities.txt"
for suite in audio q128 worst base; do
  "$rtl/sim" +FW="$rtl/fw.hex" +VEC="$vectors/$suite" +MODE=3 +PERIOD=3 +FIRST=0 +LAYERS=12 \
    > "$out/$suite.log" 2>&1
  grep '^STREAM_PASS tasks=12 ' "$out/$suite.log"
done
