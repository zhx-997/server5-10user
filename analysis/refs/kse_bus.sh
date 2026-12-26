set -euo pipefail
kse=$(realpath "$1")
out=$(realpath -m "$2")
test "$(git -C "$kse" rev-parse HEAD)" = a77db036aa4394c43329c1686f6f2373adab7165
test "$(git -C "$kse/third-party/e203" rev-parse HEAD)" = 5895d5bfba688ac48ea6fe011c27ba983b6f6445
mkdir -p "$out"
g="$kse/third-party/e203/rtl/e203/general"
verilator --binary --assert --timing --timescale 1ns/1ps -j 2 -Wno-fatal -Wno-WIDTH \
  --top-module kse_bus --Mdir "$out/obj" analysis/refs/kse_bus.sv \
  "$g"/sirv_gnrl_{dffs,bufs,icbs,xchecker}.v "$kse"/rtl/kse_soc/kse_{sram_ctrl,shared_sram,sys_bus}.sv \
  "$kse"/tb/kse_soc/{kse_sram_sys_wrap,kse_param_loader}.sv "$kse"/tb/models/RAMSP4096X16_beh.sv
"$out/obj/Vkse_bus" +LOADER_IMAGE="$kse/data/vectors/params/params.hex" | tee "$out/trace.log"
grep -q '^KSE_BUS_PASS' "$out/trace.log"
