set -euo pipefail
kse=$(realpath "$1")
out=$(realpath -m "$2")
test "$(git -C "$kse" rev-parse HEAD)" = a77db036aa4394c43329c1686f6f2373adab7165
test "$(git -C "$kse/third-party/e203" rev-parse HEAD)" = 5895d5bfba688ac48ea6fe011c27ba983b6f6445
mkdir -p "$out/scratch"
export TMPDIR="$out/scratch" TMP="$out/scratch" TEMP="$out/scratch"
# Export the pinned Linux sources and test data together. This also keeps
# the shell file list and relative include paths independent of checkout EOL.
src="$out/source"
mkdir -p "$src/third-party/e203"
git -C "$kse" -c core.autocrlf=false archive HEAD rtl firmware/kse tb/models \
  tools/kse_soc/kse_soc_sim.sh tools/kse_soc/bin2itcm.py tb/kse_soc/kse_param_loader.sv \
  data/vectors/tasks | tar -xf - -C "$src"
git -C "$kse/third-party/e203" -c core.autocrlf=false archive HEAD rtl/e203 \
  | tar -xf - -C "$src/third-party/e203"
kse="$src"
data="$kse/data/vectors/tasks"
for task in 00 01; do
  test "$(wc -l < "$data/task_${task}_img.hex")" -eq 80592
  test "$(wc -l < "$data/task_${task}_out.hex")" -eq 1584
done
make -C "$kse/firmware/kse" BUILD="$out/fw" RISCV=riscv64-unknown-elf-
fw="$out/fw/kse_fw.itcm.hex"
count=$(wc -l < "$fw")
test "$count" -gt 0
e="$kse/third-party/e203/rtl/e203"
bash "$kse/tools/kse_soc/kse_soc_sim.sh" synfiles > "$out/rtl.f"
verilator --binary --assert -j 2 --timing --timescale 1ns/1fs \
  --top-module kse_system --Mdir "$out/obj" -Wno-fatal -Wno-WIDTH \
  -Wno-TIMESCALEMOD -Wno-PINMISSING \
  -I"$e/core" -I"$e/perips" -I"$e/perips/apb_i2c" -f "$out/rtl.f" \
  "$kse"/tb/models/RAMSP{128,1024,4096}X16_beh.sv \
  "$kse/tb/kse_soc/kse_param_loader.sv" analysis/refs/kse_system.sv
while read -r task sample label; do
  printf -v id '%02d' "$task"
  "$out/obj/Vkse_system" +FW="$fw" +BOOT_WORDS="$count" +SAMPLE="$sample" \
    +LOADER_IMAGE="$data/task_${id}_img.hex" +GOLDEN="$data/task_${id}_out.hex" \
    | tee "$out/result_$id.log"
  grep -q "^KSE_SOC_PASS sample=$sample layers=12 words=80592 reads=80592 writes=1584 replies=82176 bytes=6336 " \
    "$out/result_$id.log"
done < "$data/tasks.txt"
test -s "$out/result_00.log"
test -s "$out/result_01.log"
