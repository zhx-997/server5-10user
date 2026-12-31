// Nangate45 bindings for Q128, preserving its byte masks, row selection,
// attached TCM sizes, synchronous read latency and optional forwarding.
module kwt_banked_sram #(parameter AW=17,DW=32,LIVE_LAST_READ=0)(
  input wire clk,cs,we,input wire [AW-1:0] addr,input wire [DW/8-1:0] mask,
  input wire [DW-1:0] din, output wire [DW-1:0] dout
);
  wire [DW-1:0] data;
  sirv_sim_ram #(.DP(1<<AW),.DW(DW),.MW(DW/8),.AW(AW)) storage(
    .clk(clk),.cs(cs),.we(we),.addr(addr),.din(din),.wem(mask),.dout(data));
  if(LIVE_LAST_READ) begin : live
    reg [AW-1:0] last;
    reg use_new;
    reg [DW-1:0] held;
    always @(posedge clk) begin
      if(cs && !we) begin last<=addr;use_new<=0;end
      else if(cs && we && last==addr) begin
        use_new<=1;
        for(integer j=0;j<DW/8;j=j+1)
          held[8*j+:8]<=mask[j] ? din[8*j+:8] : dout[8*j+:8];
      end
    end
    assign dout=use_new?held:data;
  end else assign dout=data;
endmodule

module kwt_sram_clock_gate(input wire clk,enable, output wire gated_clk);
  CLKGATE_X1 gate(.CK(clk),.E(enable),.GCK(gated_clk));
endmodule

module RAMSP128X16(
  input wire CLK,CEN,GWEN,RET1N,input wire [2:0] EMA,input wire [1:0] EMAW,
  input wire [6:0] A,input wire [15:0] WEN,D,output wire [15:0] Q
);
  wire [31:0] q;
  fakeram45_128x32 ram(.clk(CLK),.ce_in(!CEN),.we_in(!GWEN),
    .wd_in({16'd0,D}),.w_mask_in({16'hffff,~WEN}),.addr_in(A),.rd_out(q));
  assign Q=q[15:0];
endmodule

module RAMSP1024X16(
  input wire CLK,CEN,GWEN,RET1N,input wire [2:0] EMA,input wire [1:0] EMAW,
  input wire [9:0] A,input wire [15:0] WEN,D,output wire [15:0] Q
);
  wire [31:0] q;
  fakeram45_1024x32 ram(.clk(CLK),.ce_in(!CEN),.we_in(!GWEN),
    .wd_in({16'd0,D}),.w_mask_in({16'hffff,~WEN}),.addr_in(A),.rd_out(q));
  assign Q=q[15:0];
endmodule
