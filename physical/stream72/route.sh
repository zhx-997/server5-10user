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
for step in synth floorplan place cts grt route finish drc; do
  if [[ $step == route && -n ${DETAIL_CORES:-} ]]; then
    export NUM_CORES="$DETAIL_CORES"
  fi
  make "$step"
done
make generate_abstract
