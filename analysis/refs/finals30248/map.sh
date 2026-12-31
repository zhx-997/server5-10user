set -euo pipefail
repo=$(realpath "$1")
test "$(git -C "$repo" rev-parse HEAD)" = c95f59e2cee6b38d868c2ac205c1ec831e48bd64
test -z "$(git -C "$repo" status --porcelain -- project04)"
export PEER="$repo/project04" TOP=finals30248_components REPAIR=1
export RUN=$(realpath -m "$2")
base="$PWD/analysis/refs/finals30248"
mkdir -p "$RUN/scratch"
export TMPDIR="$RUN/scratch" TMP="$RUN/scratch" TEMP="$RUN/scratch"
test -s "$PDK/lib/NangateOpenCellLibrary_typical.lib"
iverilog -g2012 -DSYNTHESIS -s "$TOP" -o "$RUN/ports.vvp" \
  physical/stream72/models.sv analysis/refs/q128/memory.sv "$base/components.sv" "$PEER"/hardware/rtl/*.sv
(cd "$RUN" && yosys -ql map.log -c "$base/area.tcl")
openroad -no_init -no_splash -threads 2 -exit physical/stream72/sta.tcl > "$RUN/sta.log" 2>&1
tail -5 "$RUN/sta.log"
test -f "$RUN/coverage.rpt"
test ! -s "$RUN/coverage.rpt"
