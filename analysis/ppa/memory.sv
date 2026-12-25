// Public 45 nm timing proxies. Each baseline local bank uses the low half of
// a full-width macro. Count the entire macro, including the spare bits.
module kwt_sram_sim #(parameter AW=10) (
  input wire clk,en,we, input wire [AW-1:0] addr, input wire [15:0] wdata,
  output wire [15:0] rdata
);
  wire [31:0] q;
  generate
    if (AW==10) begin: x
      fakeram45_1024x32 ram(.clk(clk), .ce_in(en), .we_in(we), .addr_in(addr),
        .wd_in({16'b0,wdata}), .w_mask_in(32'hffffffff), .rd_out(q));
    end else if (AW==7) begin: wy
      fakeram45_128x32 ram(.clk(clk), .ce_in(en), .we_in(we), .addr_in(addr),
        .wd_in({16'b0,wdata}), .w_mask_in(32'hffffffff), .rd_out(q));
    end else begin: unsupported
      bad_sram_geometry stop();
    end
  endgenerate
  assign rdata=q[15:0];
endmodule

module kwt_banked_sram #(parameter DW=32, AW=17) (
  input wire clk,rst_n,cs,we, input wire [AW-1:0] addr,
  input wire [DW-1:0] din, input wire [DW/8-1:0] wem, output wire [DW-1:0] dout
);
  reg [6:0] selected;
  wire [31:0] q[0:127];
  wire [31:0] mask={{8{wem[3]}},{8{wem[2]}},{8{wem[1]}},{8{wem[0]}}};
  always @(posedge clk) if (cs && !we) selected<=addr[16:10];
  genvar i;
  generate for(i=0;i<128;i=i+1) begin: bank
    fakeram45_1024x32 ram(.clk(clk),.ce_in(cs && addr[16:10]==i),.we_in(we),
      .addr_in(addr[9:0]),.wd_in(din),.w_mask_in(mask),.rd_out(q[i]));
  end endgenerate
  assign dout=q[selected];
endmodule

(* blackbox *) module fakeram45_128x32(input clk,ce_in,we_in,input [6:0] addr_in,
  input [31:0] wd_in,w_mask_in,output [31:0] rd_out); endmodule
(* blackbox *) module fakeram45_1024x32(input clk,ce_in,we_in,input [9:0] addr_in,
  input [31:0] wd_in,w_mask_in,output [31:0] rd_out); endmodule
(* blackbox *) module fakeram45_64x32(input clk,ce_in,we_in,input [5:0] addr_in,
  input [31:0] wd_in,w_mask_in,output [31:0] rd_out); endmodule
(* blackbox *) module fakeram45_128x64(input clk,ce_in,we_in,input [6:0] addr_in,
  input [63:0] wd_in,w_mask_in,output [63:0] rd_out); endmodule
