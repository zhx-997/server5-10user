set -euo pipefail
up=$(realpath "$1")
main=$(realpath "$2")
w11=$(realpath "$3")
dest=$(realpath -m "$4")
test -s "$main/stream.bin"
for suite in audio deferred period4 period5; do test -s "$main/$suite.log"; done
test ! -e "$dest"
mkdir -p "$dest/scratch"
export TMPDIR="$dest/scratch" TMP="$dest/scratch" TEMP="$dest/scratch"
export MAKEFLAGS=--jobserver-style=pipe
ulimit -c 0
records=analysis/stream24/results
python3 -B soc/stream24/replay.py "$dest/vectors12" --weight-bits 12 --accuracy "$records/accuracy_w12.json"
python3 -B soc/stream24/replay.py "$dest/original" --accuracy "$records/accuracy_original_weights.json"
python3 -B soc/stream24/replay.py "$dest/f11" --output-bits 16 --accuracy analysis/stream72/accuracy.json
function measure_fc1_variant() {
  local target=$dest/$1 vectors=$2
  shift 2
  mkdir "$target"
  python3 -B soc/stream72/build.py "$up" "$target" --jobs 2 "$@" >"$target/compile.log" 2>&1
  "$target/sim" +VEC="$vectors/audio" +FW="$target/fw.hex" +MODE=3 +PERIOD=3 \
    +FIRST=0 +LAYERS=12 >"$target/audio.log" 2>&1
  grep '^STREAM_PASS tasks=12 ' "$target/audio.log"
}
measure_fc1_variant poll "$w11" --stream24 14 --rows 5 --weight-bits 11 --poll
measure_fc1_variant w12 "$dest/vectors12" --stream24 14 --rows 5 --weight-bits 12
measure_fc1_variant precise "$dest/original" --stream24 14 --rows 5
measure_fc1_variant y16 "$dest/f11" --stream24 16 --rows 5
measure_fc1_variant four "$dest/original" --stream24 14 --rows 4
python3 -B analysis/stream24/study.py "$main" "$dest/w12" "$dest/precise" \
  "$dest/y16" "$dest/four" "$dest/poll" "$dest/results"
cmp "$dest/results/study.csv" "$records/study.csv"
