// Binding for the shared memory wrapper already used by the P7 platform.
module sirv_sim_ram #(parameter DP=512, FORCE_X2ZERO=0, DW=32, MW=4, AW=32)(
  input wire clk,input wire [DW-1:0] din,input wire [AW-1:0] addr,
  input wire cs,we,input wire [MW-1:0] wem,output wire [DW-1:0] dout
);
  kwt_banked_sram #(.AW(AW),.DW(DW)) tcm(
    .clk(clk),.rst_n(1'b1),.cs(cs),.we(we),.addr(addr),.din(din),.wem(wem),.dout(dout));
endmodule
