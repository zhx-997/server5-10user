#!/usr/bin/env bash
# From the repository root. Keep RAMs as synchronous memory black boxes.
set -euo pipefail
trap 'echo "Failed at line $LINENO" >&2' ERR
root="$(pwd)"
p7=soc/p7
p8=soc/p8
out="$(mktemp -d "$root/$p8/synth.XXXXXXXX")"
echo "Build $out"
cp "$p7/rtl/kwt43_core.sv" "$out/"
awk '/^--- a\// { take = ($2 == "a/kwt43_core.sv") } take' "$p8/integration.patch" |
  patch -d "$out" --batch --fuzz=0 -p1
grep -q 'output_keys()' "$out/kwt43_core.sv"
cat > "$out/memory.v" <<'VERILOG'
(* blackbox *) module kwt_sram_sim #(parameter AW=10)
  (input clk,en,we, input [AW-1:0] addr, input [15:0] wdata, output [15:0] rdata);
endmodule
(* blackbox *) module kwt_banked_sram #(parameter DW=32, AW=17)
  (input clk,rst_n,cs,we, input [AW-1:0] addr, input [DW-1:0] din,
   input [DW/8-1:0] wem, output [DW-1:0] dout);
endmodule
VERILOG
for top in kwt_mul16_pipe kwt43_icb_master kwt_shared_sram kwt_system_ingress kwt_nice_core; do
  params=""
  case "$top" in
    kwt_system_ingress) files="$p8/rtl/kwt_panel_release.sv $p8/rtl/$top.sv" ;;
    kwt_nice_core)
      params="chparam -set MEM_BASE 32'hA0000000 -set MEM_BYTES 524288 kwt_nice_core;"
      files=""
      while read -r rel || [[ -n "$rel" ]]; do
        name="${rel##*/}"
        [[ -n "$name" && "$name" != kwt_rice_pack.sv ]] || continue
        if [[ "$name" == kwt43_core.sv ]]; then files+=" \"$out/kwt43_core.sv\""
        elif [[ -f "$p8/rtl/$name" ]]; then files+=" $p8/rtl/$name"
        elif [[ -f "$p7/rtl/$name" ]]; then files+=" $p7/rtl/$name"
        else files+=" v4.3/$rel"; fi
      done < v4.3/rtl.f ;;
    *) files="$p8/rtl/$top.sv" ;;
  esac
  yosys -ql "$out/$top.log" -p "read_verilog -sv -DSYNTHESIS \"$out/memory.v\" $files;
      $params hierarchy -check -top $top; synth -noabc;
      check -assert; stat; write_verilog -noattr \"$out/$top.v\"" || { tail -50 "$out/$top.log"; exit 1; }
  echo "SYNTH_PASS $top"
  tail -100 "$out/$top.log" | grep -E 'Number of cells:|problems|kwt_sram_sim|kwt_banked_sram|cells$' || true
  case "$top" in
    kwt_mul16_pipe) benches="tb_mul_fc1"; extra="" ;;
    kwt43_icb_master) benches="tb_icb_elastic tb_icb_turnover tb_icb_forward"; extra="" ;;
    kwt_shared_sram) benches="tb_shared"; extra="$p8/tb/kwt_banked_sram.sv" ;;
    kwt_system_ingress) benches="tb_ingress"; extra="" ;;
    *) continue ;;
  esac
  for tb in $benches; do
    src="$p8/tb/$tb.sv"
    if [[ "$tb" == tb_icb_turnover ]]; then src="$p7/tb/$tb.sv"; fi
    iverilog -g2012 -s "$tb" -o "$out/$tb" "$src" "$out/$top.v" $extra
    vvp "$out/$tb"
    echo "NETLIST_PASS $tb"
  done
done
