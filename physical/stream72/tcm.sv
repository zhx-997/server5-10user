// The public TCM wrapper supplies 32 Ki x 64 ITCM and 64 Ki x 32 DTCM.
// All byte lanes are kept. Only the bank serving this request is enabled.
module sirv_sim_ram #(parameter DP=512, FORCE_X2ZERO=0, DW=32, MW=4, AW=32)(
  input wire clk,input wire [DW-1:0] din,input wire [AW-1:0] addr,
  input wire cs,we,input wire [MW-1:0] wem,output wire [DW-1:0] dout
);
  localparam BANKS=DP/1024;
  if ((DW!=32 && DW!=64) || MW*8!=DW || (1<<AW)!=DP || AW<11) begin : unsupported
    unsupported_tcm_geometry reject();
  end
  reg [AW-11:0] selected;
  wire [DW-1:0] words[0:BANKS-1];
  always @(posedge clk) if(cs && !we) selected<=addr[AW-1:10];
  for(genvar i=0;i<BANKS;i=i+1) begin : row
    for(genvar j=0;j<DW/32;j=j+1) begin : word
      wire [3:0] be=wem[j*4+:4];
      fakeram45_1024x32 bank(.clk(clk),.ce_in(cs && addr[AW-1:10]==i),.we_in(we),
        .addr_in(addr[9:0]),.wd_in(din[j*32+:32]),.rd_out(words[i][32*j+:32]),
        .w_mask_in({{8{be[3]}},{8{be[2]}},{8{be[1]}},{8{be[0]}}}));
    end
  end
  assign dout=words[selected];
endmodule
