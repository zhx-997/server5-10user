set -euo pipefail
source_dir=$(realpath "$1")
build=$(realpath -m "$2")
export TOP=kwt_e203_soc_top STREAM24=14 REPAIR=1
export RUN="$build/soc" AREA_DIR="$build/area"
mkdir -p "$build/scratch" "$RUN"
export TMPDIR="$build/scratch" TEMP="$build/scratch" TMP="$build/scratch"
scripts="$PWD/physical/stream72"
test -s "$PDK/lib/NangateOpenCellLibrary_typical.lib"
python3 -B "$scripts/map.py" "$source_dir" "$PDK" "$RUN" --target soc \
   --stream24 14 --rows 5 --weight-bits 11 > "$RUN/console.log" 2>&1
(cd "$RUN" && yosys -ql tie.log -c "$scripts/ties.tcl")
openroad -no_init -no_splash -threads 2 -exit "$scripts/sta.tcl" > "$RUN/sta.log" 2>&1
tail -5 "$RUN/sta.log"
test -f "$RUN/coverage.rpt"
test ! -s "$RUN/coverage.rpt"
test -f "$RUN/limits.rpt"
test ! -s "$RUN/limits.rpt"
yosys -ql "$RUN/area.log" -c "$scripts/area.tcl"
python3 -B "$scripts/map.py" "$source_dir" "$PDK" "$build/contest" --target contest \
  --stream24 14 --rows 5 --weight-bits 11 > "$build/contest.log" 2>&1
test -s "$build/contest/macros.json"
test -s "$build/contest/defines.f"
