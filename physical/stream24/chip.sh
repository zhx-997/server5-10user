set -eo pipefail
export SOC_SOURCE=$(realpath "$1")
bridge=$(realpath "$2")
handoff=$(realpath -m "$3")
export WORK_HOME=$(realpath -m "$4")
export FC1_ROOT="$PWD" TOP=kwt_e203_soc_top STREAM24_PNR=1
export FINAL_DIR="$WORK_HOME/results/nangate45/$TOP/base"
export TMPDIR="$WORK_HOME/scratch" TMP="$WORK_HOME/scratch" TEMP="$WORK_HOME/scratch"
export MAKEFLAGS=--jobserver-style=pipe
export NUM_CORES="${NUM_CORES:-2}" DETAIL_CORES="${DETAIL_CORES:-2}"
mkdir -p "$handoff" "$TMPDIR"
source "$ORFS_ROOT/env.sh"
cd "$FC1_ROOT"
set -u
export PDK="$FLOW_HOME/platforms/nangate45"
sha256sum --check "$bridge/sources.sha256"
if [[ ! -e "$handoff/chip.v" ]]; then
  (cd "$handoff" && yosys -ql chip.log -c "$FC1_ROOT/physical/stream24/chip.tcl")
  sha256sum "$SOC_SOURCE/hierarchical.v" "$handoff/chip.v" > "$handoff/sources.sha256"
fi
sha256sum --check "$handoff/sources.sha256"
test "$(head -1 "$bridge/sources.sha256" | cut -d' ' -f1)" = "$(sha256sum "$SOC_SOURCE/hierarchical.v" | cut -d' ' -f1)"
test "$(head -1 "$handoff/sources.sha256" | cut -d' ' -f1)" = "$(sha256sum "$SOC_SOURCE/hierarchical.v" | cut -d' ' -f1)"
python3 -B physical/stream24/inventory.py "$SOC_SOURCE" "$bridge/block.json" "$handoff/platform.json"
bash physical/stream72/route.sh "$WORK_HOME" chip "$bridge" "$handoff/chip.v"
GRID_STAGE=6_final openroad -no_init -no_splash -threads 1 -exit physical/stream24/rails.tcl \
  | tee "$WORK_HOME/rails.log"
bash physical/stream24/layout_checks.sh
