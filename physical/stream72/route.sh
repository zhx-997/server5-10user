set -eo pipefail
export FC1_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
export WORK_HOME="$(realpath -m "$1")"
export DESIGN_CONFIG="$FC1_ROOT/physical/stream72/$2.mk"
if [[ $2 == bridge ]]; then
  export COLUMN_DIR="$(realpath "$3")/results/nangate45/fc1_column/base"
  test -s "$COLUMN_DIR/fc1_column_typ.lib"
  test -s "$COLUMN_DIR/fc1_column.lef"
elif [[ $2 == chip ]]; then
  export BRIDGE_DIR="$(realpath "$3")/results/nangate45/fc1_bridge/base"
  export CHIP_NETLIST="$(realpath "$4")"
  test -s "$BRIDGE_DIR/fc1_bridge_typ.lib"
  test -s "$BRIDGE_DIR/fc1_bridge.lef"
  test -s "$CHIP_NETLIST"
  openroad -no_init -no_splash -threads 2 -exit "$FC1_ROOT/physical/stream72/access.tcl"
  if [[ ${STREAM24_PNR:-0} == 1 ]]; then
    sha256sum "$BRIDGE_DIR/fc1_access.lef" "$BRIDGE_DIR/fc1_bridge_typ.lib" \
      "$BRIDGE_DIR/6_final.gds" > "$WORK_HOME/bridge_inputs.sha256"
  fi
fi
export NUM_CORES="${NUM_CORES:-4}"
export TMPDIR="$WORK_HOME/scratch" TMP="$WORK_HOME/scratch" TEMP="$WORK_HOME/scratch"
mkdir -p "$TMPDIR"
cd "$ORFS_ROOT"
source ./env.sh
cd flow
export FLOW_HOME="$PWD"
set -u
openroad -version
yosys -V
for step in synth floorplan place cts grt route; do
  if [[ $step == route && -n ${DETAIL_CORES:-} ]]; then
    export NUM_CORES="$DETAIL_CORES"
  fi
  make "$step"
done
if [[ $2 == chip ]]; then
  export PDK="$FLOW_HOME/platforms/nangate45"
  export FINAL_DIR="$WORK_HOME/results/nangate45/kwt_e203_soc_top/base"
  export REFERENCE_DIR="$WORK_HOME/reference"
  mkdir -p "$REFERENCE_DIR"
  (cd "$REFERENCE_DIR" && openroad -no_init -no_splash -threads "$NUM_CORES" \
    -exit "$FC1_ROOT/physical/stream72/reference_rc.tcl" | tee reference.log)
  export FC1_PASS_SPEF="$REFERENCE_DIR/measured.spef"
  test -s "$FC1_PASS_SPEF"
  make do-route PRE_DETAIL_ROUTE_TCL="$FC1_ROOT/physical/stream72/extracted_repair.tcl"
  bash "$FC1_ROOT/physical/stream72/chip_finish.sh"
  make drc -o "$FINAL_DIR/6_final.gds"
else
  make finish
  make drc
  make generate_abstract
fi
