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
period=5
if [[ ${STREAM24:-0} != 0 ]]; then
  [[ $ack == commit && ( $rows == 4 || $rows == 5 ) ]]
  [[ $STREAM24 == 14 || $STREAM24 == 16 ]]
  period=3
else
  [[ $rows == 2 || $rows == 4 || $rows == 8 ]]
fi
[[ $mode == 3 || ( $mode == 2 && $rows == 4 ) ]]
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TEMP="$out/scratch" TMP="$out/scratch"
for suite in worst base audio; do
  test ! -e "$out/$suite.saif"
  test ! -e "$out/$suite.log"
done
if [[ ${STREAM24:-0} != 0 ]]; then
  cmp "$fw" "$RTL_DIR/fw.hex"
  sha256sum "$fw" | cut -d' ' -f1 > "$out/firmware.sha256"
  sha256sum "$(dirname "$SOC_DB")/hierarchical.v" | cut -d' ' -f1 > "$out/netlist.sha256"
fi
jobs=()
for suite in worst base audio; do
  dir="$vectors/$suite"
  if [[ $suite == audio ]]; then dir="$audio"; fi
  FC1_SAIF="$out/$suite.saif" "$sim" +VEC="$dir" +FW="$fw" \
    +MODE="$mode" +PERIOD="$period" +FIRST=0 +LAYERS=12 >"$out/$suite.log" 2>&1 &
  jobs+=("$!")
done
for pid in "${jobs[@]}"; do
  wait "$pid"
done
if [[ ${STREAM24:-0} != 0 ]]; then
  python3 -B analysis/stream24/check.py gate "$RTL_DIR" "$out" --bits "$STREAM24" --rows "$rows"
else
  python3 -B analysis/stream72/check_gate.py "$out/worst.log" "$out/base.log" \
    --write-ack "$ack" --rows "$rows" --mode "$mode"
fi
for suite in worst base audio; do
  grep -q '^STREAM_PASS tasks=12 ' "$out/$suite.log"
  grep -q '^FC1_SAIF tasks=12 ' "$out/$suite.log"
  export POWER_DIR="$out/$suite" ACTIVITY="$out/$suite.saif"
  openroad -no_init -no_splash -threads 2 -exit physical/stream72/power.tcl \
    2>&1 | tee "$out/$suite.power.log"
done
