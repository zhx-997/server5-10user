set -euo pipefail
soc=$(realpath "$1")
binary=$(realpath "$2")
fw=$(realpath "$3")
vectors=$(realpath "$4")
out=$(realpath -m "$5")
mkdir -p "$out/scratch"
ulimit -c 0
export TMPDIR="$out/scratch" TMP="$out/scratch" TEMP="$out/scratch"
export SOC_DB="$soc/buffered.odb" STREAM24=14
export POWER_DIR="$out/window" ACTIVITY="$out/window.saif"
test ! -e "$ACTIVITY"
test -s "$SOC_DB"
sha256sum "$soc/hierarchical.v" "$binary" "$fw" | cut -d' ' -f1 > "$out/identities.txt"
FC1_SAIF="$ACTIVITY" stdbuf -oL "$binary" +VEC="$vectors" +FW="$fw" +MODE=3 +PERIOD=3 \
  +FIRST=0 +LAYERS=12 >"$out/window.log" 2>&1
grep '^STREAM_PASS tasks=12 ' "$out/window.log"
grep '^FC1_SAIF tasks=12 ' "$out/window.log"
openroad -no_init -no_splash -threads 2 -exit physical/stream72/audit_pins.tcl >"$out/window.power.log" 2>&1
tail -4 "$out/window.power.log"
