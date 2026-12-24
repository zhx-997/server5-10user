// SPDX-License-Identifier: MIT
// Public simulation only. One synchronous port, byte enables, no reset of data.
module kwt_banked_sram #(parameter integer DW=32, AW=17)(
  input wire clk,rst_n,cs,we,
  input wire [AW-1:0] addr, input wire [DW-1:0] din,
  input wire [DW/8-1:0] wem, output reg [DW-1:0] dout
);
  reg [DW-1:0] mem [0:(1<<AW)-1];
  always @(posedge clk) if(cs) begin
    if(!we) dout<=mem[addr];
    else for(integer i=0;i<DW/8;i=i+1)
      if(wem[i]) mem[addr][8*i+:8]<=din[8*i+:8];
  end
endmodule
