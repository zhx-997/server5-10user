`timescale 1ns/1fs
// Observe the original testbench after the E203 has reported completion.
// Only the real shared SRAM supplies the values used by the next layer.
module stream24_readback;
  wire active, high_clk;
  stream_tb bench(.activity(active),.high_clock(high_clk));
  string destination;
  integer file_handle, layers;
  bit saved=0;
  initial begin
    if (!$value$plusargs("READBACK=%s",destination) ||
        !$value$plusargs("LAYERS=%d",layers) || layers!=1)
      $fatal(1,"A single layer and an SRAM export path are required");
    wait ((bench.pins & bench.oe) === 32'h400);
    if (bench.done_at==0 || bench.seen_y!=bench.RESULT_WORDS)
      $fatal(1,"Incomplete matrix at firmware notification");
    file_handle=$fopen(destination,"w");
    if (!file_handle) $fatal(1,"Cannot open result file");
    for (integer i=0;i<bench.RESULT_WORDS;i++) $fdisplay(file_handle,"%08x",bench.stored(i));
    $fclose(file_handle);
    saved=1;
    $display("SRAM_EXPORT words=%0d",bench.RESULT_WORDS);
  end
  final if (!saved) $fatal(1,"No SRAM export");
endmodule
