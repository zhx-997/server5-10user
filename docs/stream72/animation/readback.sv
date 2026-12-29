// Read only the simulation memory when the firmware notifies the host.
// The FC1 timing window has already closed on the last SRAM acknowledgement.
`timescale 1ns/1fs
`define BENCH $root.stream_tb
module keyword_readback;
  integer output_fd, metrics_fd;
  integer completed = 0;
  string file_base;
  initial begin
    if (!$value$plusargs("READBACK=%s",file_base)) $fatal(1,"missing READBACK");
  end
  always @(negedge `BENCH.measure) begin
    if (`BENCH.done_at > 0) begin
      if (completed != 0 || `BENCH.nlayers != 1 || `BENCH.seen_y != 12672)
        $fatal(1,"expected one complete FC1 invocation");
      if ((`BENCH.pins & `BENCH.oe) !== 32'h400)
        $fatal(1,"missing firmware completion notification");
      output_fd = $fopen({file_base,".hex"},"w");
      if (!output_fd) $fatal(1,"cannot write readback");
      for (integer i=0; i<12672; i=i+1) begin
        $fdisplay(output_fd,"%08x",`BENCH.dut.u_shared_sram.u_storage.mem[24576+i]);
      end
      $fclose(output_fd);
      metrics_fd = $fopen({file_base,".csv"},"w");
      if (!metrics_fd) $fatal(1,"cannot write timing");
      $fdisplay(metrics_fd,"layer,loads,reads,writes,dispatch,first_read,load_end,cycles");
      $fdisplay(metrics_fd,"%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",
        `BENCH.layer,`BENCH.written,`BENCH.reads,`BENCH.seen_y,
        `BENCH.launched-`BENCH.start_cycle+1,`BENCH.read_at-`BENCH.start_cycle+1,
        `BENCH.loaded-`BENCH.start_cycle+1,`BENCH.done_at-`BENCH.start_cycle+1);
      $fclose(metrics_fd);
      completed=1;
    end
  end
  final begin
    if (completed != 1) $fatal(1,"no SRAM image");
  end
endmodule
bind stream_tb keyword_readback readback_stream72();
`undef BENCH
