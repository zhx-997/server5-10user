set -euo pipefail
out=$(realpath -m "$1")
vectors=$(realpath "$2")
mkdir -p "$out"
iverilog -g2012 -s shared_tb -o "$out/shared.vvp" \
  soc/stream72/tb/kwt_banked_sram.sv soc/stream72/platform/kwt_shared_sram.sv soc/stream72/tb/shared_tb.sv
vvp "$out/shared.vvp"
iverilog -g2012 -s tb_mul_fc1 -o "$out/multiply.vvp" \
  soc/stream72/rtl/kwt_mul16_pipe.sv soc/stream72/tb/tb_mul_fc1.sv
vvp "$out/multiply.vvp"
iverilog -g2012 -s tb_kwt_stream_dot -o "$out/dot.vvp" \
  soc/stream72/rtl/kwt_mul16_pipe.sv soc/stream72/rtl/kwt_quantize.sv soc/stream72/rtl/kwt43_dot.sv \
  soc/stream72/tb/tb_kwt_stream_dot.sv
vvp "$out/dot.vvp"
iverilog -g2012 -s loader_tb -o "$out/loader.vvp" \
  soc/stream72/rtl/fc1_loader.sv soc/stream72/tb/loader_tb.sv
for suite in worst base; do
  vvp "$out/loader.vvp" +VEC="$vectors/$suite"
done
python3 -B reference/py/test_precision_metrics.py
