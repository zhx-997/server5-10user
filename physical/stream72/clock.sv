// Nangate45 binding for the E203 low-level enable latch and AND gate.
module e203_clkgate(input wire clk_in,test_mode,clock_en,output wire clk_out);
  CLKGATE_X1 gate(.CK(clk_in),.E(clock_en|test_mode),.GCK(clk_out));
endmodule
