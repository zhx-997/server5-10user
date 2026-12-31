set -euo pipefail
repo=$(realpath "$1")
export RUN=$(realpath -m "$2")
test "$(git -C "$repo" rev-parse HEAD)" = 4840d2610182dcf552ccfa6fa77e867e36b3d121
export Q128_SRC="$repo/projects/ffn1/reference_sleep/cases/reference_sleep"
export TOP=kwt_ffn1_soc REPAIR=1
base="$PWD/physical/stream72"
script="$PWD/analysis/refs/q128"
mkdir -p "$RUN/scratch"
export TMPDIR="$RUN/scratch" TMP="$RUN/scratch" TEMP="$RUN/scratch"
cd "$RUN"
yosys -ql map.log -c "$script/map.tcl"
yosys -ql tie.log -c "$base/ties.tcl"
openroad -no_init -no_splash -threads 2 -exit "$base/sta.tcl" >sta.log 2>&1
tail -5 sta.log
