set -euo pipefail
kse=$(realpath "$1")
out=$(realpath -m "$2")
test "$(git -C "$kse" rev-parse HEAD)" = a77db036aa4394c43329c1686f6f2373adab7165
mkdir -p "$out"
r="$kse/rtl/kse"
v="$kse/data/vectors"
test "$(wc -l < "$v/params/params.hex")" -eq 79008
for n in 00 01; do
    test "$(wc -l < "$v/samples/s${n}_output.hex")" -eq 76032
    test "$(wc -l < "$v/samples/s${n}_sample_input.hex")" -eq 6336
    test "$(wc -l < "$v/samples/s${n}_sample_output.hex")" -eq 6336
done
verilator --binary --assert -j 2 --timing --timescale 1ns/1ps \
  --top-module kse_tb --Mdir "$out/obj" -Wno-fatal -Wno-WIDTH \
  "$r"/kse_{pkg,arith,exp_rom,gelu_rom,post,softmax,ln,mac_array,rowstore,pfifo,loader,mm,pass,top}.sv \
  "$kse"/tb/models/RAMSP{1024,128}X16_beh.sv analysis/refs/kse_tb.sv
"$out/obj/Vkse_tb" +DATA="$v" | tee "$out/trace.log"
grep -q '^KSE_PASS samples=2 layers=24 bytes=152064' "$out/trace.log"
