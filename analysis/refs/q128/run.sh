set -euo pipefail
repo=$(realpath "$1")
out=$(realpath -m "$2")
test "$(git -C "$repo" rev-parse HEAD)" = 4840d2610182dcf552ccfa6fa77e867e36b3d121
test -z "$(git -C "$repo" status --porcelain -- projects/ffn1/reference_sleep)"
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TEMP="$out/scratch" TMP="$out/scratch"
export MAKEFLAGS=--jobserver-style=pipe
ulimit -c 0
cd "$repo/projects/ffn1/reference_sleep"
sha256sum --quiet -c SHA256SUMS
cd cases/reference_sleep
verilator --binary --timing --assert --top-module tb_soc -j 1 --Mdir "$out/obj" \
  -Wno-fatal -DDISABLE_SV_ASSERTION -Ivendor/e203/rtl/e203/core -Ioutput/firmware -Itests -Irtl \
  -f filelists/soc.f tests/macro_fixtures.sv tests/tb_soc_power.sv > "$out/build.log" 2>&1
for mode in continuous reset_each_task; do
  flags=()
  if [[ $mode == continuous ]]; then flags=(+continuous); fi
  "$out/obj/Vtb_soc" +tasks=12 +profile +fast_checks +host_continuous +cycle_breakdown \
      "${flags[@]}" > "$out/$mode.log" 2>&1
  grep '^SOC_PASS tasks=12 ' "$out/$mode.log"
done
