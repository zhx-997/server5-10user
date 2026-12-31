`timescale 1ns/1fs
module q128_probe(output wire activity, high_clock);
  tb_soc bench();
  // The original bench resets activity_closed between tasks, while
  // power_started remains asserted until the next initialization.
  assign activity=bench.measuring && bench.activity_window;
  assign high_clock=bench.clk;
endmodule
