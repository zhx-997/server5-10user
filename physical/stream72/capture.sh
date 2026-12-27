set -euo pipefail
sim=$(realpath "$1")
fw=$(realpath "$2")
vectors=$(realpath "$3")
audio=$(realpath "$4")
out=$(realpath -m "$5")
ack=$6
rows=$7
mode=$8
test -x "$sim"
test -s "$fw"
test -s "$SOC_DB"
test -s "$PDK/lib/NangateOpenCellLibrary_typical.lib"
[[ $ack == commit || $ack == registered ]]
[[ $rows == 2 || $rows == 4 || $rows == 8 ]]
[[ $mode == 3 || ( $mode == 2 && $rows == 4 ) ]]
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TEMP="$out/scratch" TMP="$out/scratch"
for suite in worst base audio; do
  test ! -e "$out/$suite.saif"
  test ! -e "$out/$suite.log"
done
jobs=()
for suite in worst base audio; do
  dir="$vectors/$suite"
  if [[ $suite == audio ]]; then dir="$audio"; fi
  FC1_SAIF="$out/$suite.saif" "$sim" +VEC="$dir" +FW="$fw" \
    +MODE="$mode" +PERIOD=5 +FIRST=0 +LAYERS=12 >"$out/$suite.log" 2>&1 &
  jobs+=("$!")
done
for pid in "${jobs[@]}"; do
  wait "$pid"
done
python3 -B analysis/stream72/check_gate.py "$out/worst.log" "$out/base.log" \
  --write-ack "$ack" --rows "$rows" --mode "$mode"
for suite in worst base audio; do
  grep -q '^STREAM_PASS tasks=12 ' "$out/$suite.log"
  grep -q '^FC1_SAIF tasks=12 ' "$out/$suite.log"
  export POWER_DIR="$out/$suite" ACTIVITY="$out/$suite.saif"
  openroad -no_init -no_splash -threads 2 -exit physical/stream72/power.tcl \
    2>&1 | tee "$out/$suite.power.log"
done
