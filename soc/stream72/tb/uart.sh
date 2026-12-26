set -euo pipefail
u="$(realpath "$1")/perips/apb_uart"
out=$(realpath -m "$2")
mkdir -p "$out"
for version in upstream local; do
  if [[ $version == upstream ]]; then
    rtl="$u/apb_uart.v"
  else
    rtl=soc/stream72/platform/apb_uart.v
  fi
  iverilog -g2012 -s uart_tb -o "$out/$version.vvp" "$rtl" \
    "$u"/{io_generic_fifo,uart_interrupt,uart_rx,uart_tx}.v soc/stream72/tb/uart_tb.sv
  vvp "$out/$version.vvp" > "$out/$version.log"
  grep '^UART_PASS' "$out/$version.log"
done
cmp "$out/upstream.log" "$out/local.log"
