#!/usr/bin/env bash
# The mapped design *after* slew and hold repair, not the pre-repair ABC output.
set -euo pipefail
pdk=orfs/flow/platforms/nangate45
case "$1" in
  p83) dir=build/ppa; option=(); blocks=(kwt_nice_core kwt_shared_sram kwt_system_ingress) ;;
  packed) dir=build/ppa-packed; option=(--packed-sram); blocks=(kwt_nice_core) ;;
  *) exit 2 ;;
esac
bash analysis/ppa/run.sh "$pdk" "${option[@]}"
out=build/replay-in
mkdir -p "$out"
cp "$dir/metrics.rpt" "$out/"
for top in "${blocks[@]}"; do
  cp "$dir/$top/buffered.v" "$out/$top.v"
  echo "POST_REPAIR $top"
  wc -l "$out/$top.v"
  grep -E '^[[:space:]]*(DFF|fakeram45_|INV_|CLKBUF_|BUF_)' "$out/$top.v" | awk '{print $1}' | sort | uniq -c
  grep -m1 -A6 -E '^[[:space:]]*DFF' "$out/$top.v"
  grep -m1 -A4 -E '^[[:space:]]*fakeram45_' "$out/$top.v" || true
done
(cd "$out"; sha256sum *.v metrics.rpt > netlists.sha256)
