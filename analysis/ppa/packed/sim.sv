// SPDX-License-Identifier: MIT
// Synchronous functional models for the three local memory shapes.
// Synthesis reads macro declarations instead. All local writes use full masks.
`ifndef SYNTHESIS
module fakeram45_1024x32(
  input wire clk,ce_in,we_in,input wire [9:0] addr_in,
  input wire [31:0] wd_in,w_mask_in,output reg [31:0] rd_out
);
  reg [31:0] mem [0:1023];
  always @(posedge clk) if (ce_in) begin
    if (we_in) begin
      if ((&w_mask_in)!==1'b1) $fatal(1,"partial local write %m");
      mem[addr_in]<=wd_in;
    end else rd_out<=mem[addr_in];
  end
endmodule
module fakeram45_64x32(
  input wire clk,ce_in,we_in,input wire [5:0] addr_in,
  input wire [31:0] wd_in,w_mask_in,output reg [31:0] rd_out
);
  reg [31:0] mem [0:63];
  always @(posedge clk) if (ce_in) begin
    if (we_in) begin
      if ((&w_mask_in)!==1'b1) $fatal(1,"partial local write %m");
      mem[addr_in]<=wd_in;
    end else rd_out<=mem[addr_in];
  end
endmodule
module fakeram45_128x64(
  input wire clk,ce_in,we_in,input wire [6:0] addr_in,
  input wire [63:0] wd_in,w_mask_in,output reg [63:0] rd_out
);
  reg [63:0] mem [0:127];
  always @(posedge clk) if (ce_in) begin
    if (we_in) begin
      if ((&w_mask_in)!==1'b1) $fatal(1,"partial local write %m");
      mem[addr_in]<=wd_in;
    end else rd_out<=mem[addr_in];
  end
endmodule
`endif
