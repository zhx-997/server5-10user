set -euo pipefail
mgpr=$(realpath "$1")
kse=$(realpath "$2")
out=$(realpath -m "$3")
test "$(git -C "$mgpr" rev-parse HEAD)" = 3980a38a1234db54f3e9405fe5410693a52cde05
test "$(git -C "$kse" rev-parse HEAD)" = a77db036aa4394c43329c1686f6f2373adab7165
core="$mgpr/build/optimization/rtl_sources/ffn_ag_mgpr/encoder"
mkdir -p "$out"
python3 -B analysis/refs/mgpr_vectors.py "$mgpr" "$out"
verilator --binary --timing --assert --timescale 1ns/1ps --top-module mgpr_tb \
    -Wno-fatal -Wno-WIDTH -j 3 --Mdir "$out/obj" analysis/refs/mgpr_tb.sv \
    "$kse"/tb/models/RAMSP{128,1024}X16_beh.sv "$mgpr/rtl/ffn/kwt_ffn_clock_gate.sv" \
    "$core"/*.sv "$mgpr/build/optimization/complete_soc/ffn_ag_mgpr/kwt_loading_dma_accelerator.sv"
for suite in worst base; do
    "$out/obj/Vmgpr_tb" +VEC="$out/$suite" | tee "$out/$suite.log"
    grep -q '^MGPR_PASS layers=12 words=152064' "$out/$suite.log"
done
