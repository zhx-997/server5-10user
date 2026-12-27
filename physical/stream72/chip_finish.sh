set -euo pipefail
export TOP=kwt_e203_soc_top
export FINAL_DIR="$WORK_HOME/results/nangate45/$TOP/base"
proof="$WORK_HOME/proof"
cd "$FLOW_HOME"
test -s "$FINAL_DIR/1_synth_lec.v"
test -s "$FINAL_DIR/5_route.odb"
test -f "$WORK_HOME/reports/nangate45/$TOP/base/5_route_drc.rpt"
test ! -s "$WORK_HOME/reports/nangate45/$TOP/base/5_route_drc.rpt"
make do-6_1_fill
# Kepler skips outputs in the presence of the replicated clock gates.
# Use the full endpoint proof below in its place, before releasing GDS.
make do-6_report LEC_CHECK=0
test -s "$FINAL_DIR/6_final.spef"
test -s "$FINAL_DIR/6_final.v"
export REVIEW_DIR="$WORK_HOME/replay"
openroad -no_init -no_splash -threads "$NUM_CORES" -exit "$FC1_ROOT/physical/stream72/replay.tcl" \
  | tee "$WORK_HOME/replay.log"
mkdir -p "$proof"
(cd "$proof" && yosys -ql compare.log -c "$FC1_ROOT/physical/stream72/equivalence.tcl")
grep -F 'SAT proof finished - no model found: SUCCESS!' "$proof/proof.log"
make gds -o "$WORK_HOME/logs/nangate45/$TOP/base/6_report.log"
