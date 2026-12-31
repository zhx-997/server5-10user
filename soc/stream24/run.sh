set -euo pipefail
up=$(realpath "$1")
dest=$(realpath -m "$2")
fixed=$(realpath "$3")
audio=$(realpath "$4")
mkdir -p "$dest/scratch"
export TMPDIR="$dest/scratch" TMP="$dest/scratch" TEMP="$dest/scratch"
export MAKEFLAGS=--jobserver-style=pipe
ulimit -c 0
python3 -B soc/stream72/build.py "$up" "$dest" --rows 5 --stream24 14 --weight-bits 11 --jobs 2
function run_fc1_suite() {
  local tag=$1 vectors=$2 mode=$3 period=$4
  "$dest/sim" +VEC="$vectors" +FW="$dest/fw.hex" +FIRST=0 +LAYERS=12 \
    +MODE="$mode" +PERIOD="$period" >"$dest/$tag.log" 2>&1
  grep '^STREAM_PASS tasks=12 ' "$dest/$tag.log"
}
run_fc1_suite audio "$audio" 3 3
run_fc1_suite worst "$fixed/worst" 3 3
run_fc1_suite base "$fixed/base" 3 3
run_fc1_suite deferred "$audio" 2 3
run_fc1_suite period4 "$audio" 3 4
run_fc1_suite period5 "$audio" 3 5
"$dest/sim" +VEC="$audio" +FW="$dest/fw.hex" +FIRST=2 +LAYERS=1 +MODE=3 +PERIOD=3 \
  +FAULT_SUITE >"$dest/faults.log" 2>&1
test "$(grep -c '^REJECTED ' "$dest/faults.log")" -eq 6
grep '^STREAM_PASS tasks=1 ' "$dest/faults.log"
"$dest/sim" +VEC="$audio" +FW="$dest/fw.hex" +FIRST=3 +LAYERS=1 +MODE=2 +PERIOD=3 \
  +BAD_PACKET=2 >"$dest/delayed_bad.log" 2>&1
grep BAD_CHECK_REJECTED "$dest/delayed_bad.log"
