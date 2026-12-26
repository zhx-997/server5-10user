// Zero-delay simulation of the latch-based clock gate and synchronous
// macro ports. The synthesis inputs are the platform Liberty and LEF.
module CLKGATE_X1(input wire CK,E,output wire GCK);
  reg en;
  always_latch if(!CK) en=E;
  assign GCK=CK&&en;
endmodule
module fakeram45_1024x32(input wire clk,ce_in,we_in,input wire [9:0] addr_in,
  input wire [31:0] wd_in,w_mask_in,output reg [31:0] rd_out);
  reg [31:0] mem[0:1023];
  always @(posedge clk) if(ce_in) begin
    if(we_in) mem[addr_in]<=(wd_in&w_mask_in)|(mem[addr_in]&~w_mask_in);
    else rd_out<=mem[addr_in];
  end
endmodule
module fakeram45_128x32(input wire clk,ce_in,we_in,input wire [6:0] addr_in,
  input wire [31:0] wd_in,w_mask_in,output reg [31:0] rd_out);
  reg [31:0] mem[0:127];
  always @(posedge clk) if(ce_in) begin
    if(we_in) mem[addr_in]<=(wd_in&w_mask_in)|(mem[addr_in]&~w_mask_in);
    else rd_out<=mem[addr_in];
  end
endmodule
