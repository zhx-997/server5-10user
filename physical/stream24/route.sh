set -eo pipefail
export SOC_SOURCE=$(realpath "$1")
export WORK_HOME=$(realpath -m "$2")
export FC1_ROOT="$PWD" TOP=fc1_bridge STREAM24_PNR=1
export DESIGN_CONFIG="$FC1_ROOT/physical/stream24/bridge.mk"
export NUM_CORES="${NUM_CORES:-2}"
export FINAL_DIR="$WORK_HOME/results/nangate45/$TOP/base"
export REVIEW_DIR="$WORK_HOME/replay"
export TMPDIR="$WORK_HOME/scratch" TMP="$WORK_HOME/scratch" TEMP="$WORK_HOME/scratch"
export MAKEFLAGS=--jobserver-style=pipe
mkdir -p "$TMPDIR"
source "$ORFS_ROOT/env.sh"
set -u
export PDK="$FLOW_HOME/platforms/nangate45"
if [[ ! -e "$WORK_HOME/bridge.v" ]]; then
  (cd "$WORK_HOME" && yosys -ql extract.log -c "$FC1_ROOT/physical/stream24/extract.tcl")
  sha256sum "$SOC_SOURCE/hierarchical.v" "$WORK_HOME/bridge.v" > "$WORK_HOME/sources.sha256"
fi
sha256sum -c "$WORK_HOME/sources.sha256"
python3 -B "$FC1_ROOT/physical/stream24/inventory.py" "$SOC_SOURCE" "$WORK_HOME/block.json"
cd "$FLOW_HOME"
for step in synth floorplan place cts grt route; do
  if [[ $step == route ]]; then export NUM_CORES="${DETAIL_CORES:-2}"; fi
  make "$step"
  if [[ $step == floorplan ]]; then
    GRID_STAGE=2_floorplan openroad -no_init -no_splash -threads 1 -exit \
      "$FC1_ROOT/physical/stream24/rails.tcl" | tee "$WORK_HOME/rails_floor.log"
  fi
done
test -s "$FINAL_DIR/5_route.odb"
test -f "$WORK_HOME/reports/nangate45/$TOP/base/5_route_drc.rpt"
test ! -s "$WORK_HOME/reports/nangate45/$TOP/base/5_route_drc.rpt"
make do-6_1_fill
# Compare the full state and macro boundaries, including clock-gate copies,
# using the Yosys proof after exporting the routed netlist.
make do-6_report LEC_CHECK=0
bash "$FC1_ROOT/physical/stream24/refine.sh"
make do-6_1_fill
make do-6_report LEC_CHECK=0
GRID_STAGE=6_final openroad -no_init -no_splash -threads 1 -exit \
  "$FC1_ROOT/physical/stream24/rails.tcl" | tee "$WORK_HOME/rails.log"
openroad -no_init -no_splash -threads "$NUM_CORES" -exit "$FC1_ROOT/physical/stream72/replay.tcl" \
  | tee "$WORK_HOME/replay.log"
mkdir -p "$WORK_HOME/proof"
(cd "$WORK_HOME/proof" && yosys -ql compare.log -c "$FC1_ROOT/physical/stream72/equivalence.tcl")
grep -F 'SAT proof finished - no model found: SUCCESS!' "$WORK_HOME/proof/proof.log"
make gds -o "$WORK_HOME/logs/nangate45/$TOP/base/6_report.log"
make generate_abstract -o "$WORK_HOME/logs/nangate45/$TOP/base/6_report.log"
make drc -o "$FINAL_DIR/6_final.gds"
bash "$FC1_ROOT/physical/stream24/layout_checks.sh"
