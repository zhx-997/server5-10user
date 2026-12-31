set -euo pipefail
base="$FC1_ROOT/physical/stream72"
gds="$FINAL_DIR/6_final.gds"
test -s "$gds"
test -s "$WORK_HOME/reports/nangate45/$TOP/base/6_drc.lyrdb"
python3 -B "$base/grid.py" "$gds" --report "$WORK_HOME/grid.json"
python3 -B "$base/wells.py" "$gds" --report "$WORK_HOME/wells.json"
if [[ "$TOP" == kwt_e203_soc_top ]]; then
  python3 -B "$base/boundary.py" "$PDK/gds/NangateOpenCellLibrary.gds" "$gds" \
    --report "$WORK_HOME/boundary.json"
fi
python3 -B "$base/check_layout.py" "$FLOW_HOME" "$gds" "$WORK_HOME/intact.lyrdb"
