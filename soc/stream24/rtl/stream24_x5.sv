// SPDX-License-Identifier: MIT
// A group of five consecutive rows touches five different banks. Bank
// order wraps modulo eight. Only the wrapped banks advance their address.
module stream24_x5(
  input wire clk,rst_n,scrub,input wire [9:0] scrub_addr,
  input wire wr_en,input wire [4:0] wr_block,input wire [5:0] wr_k,
  input wire [63:0] wr_data,input wire rd_en,input wire [3:0] tile,
  input wire upper,input wire [5:0] rd_k,output reg rd_valid,output wire [79:0] rd_data
);
  wire [6:0] first=tile*10+(upper?5:0);
  wire [2:0] start_bank=first[2:0];
  wire [127:0] words;
  reg [2:0] selected;
  reg pad;
  for(genvar i=0;i<8;i=i+1) begin : stripe
    wire [2:0] distance=i-start_bank;
    wire [3:0] index=first[6:3]+(i<start_bank);
    wire put=wr_en && wr_block[0]==i/4 && !(wr_block==24 && i==3);
    wire get=rd_en && distance<5 && (first!=95 || distance<4);
    kwt_sp_ram #(.AW(10)) x(.clk(clk),.en(scrub||put||get),.we(scrub||put),
      .addr(scrub?scrub_addr:put?{wr_block[4:1],wr_k}:{index,rd_k}),
      .wdata(scrub?16'd0:wr_data[16*(i%4)+:16]),.rdata(words[16*i+:16]));
  end
  always @(posedge clk) if(rd_en) begin selected<=start_bank;pad<=first==95;end
  always @(posedge clk or negedge rst_n) if(!rst_n) rd_valid<=0; else rd_valid<=rd_en;
  wire [255:0] wrapped={words,words};
  wire [79:0] ordered=wrapped[selected*16+:80];
  assign rd_data={pad?16'b0:ordered[79:64],ordered[63:0]};
`ifndef SYNTHESIS
  always @(posedge clk) if(rst_n && (rd_en&&wr_en || scrub&&(rd_en||wr_en)))
    $fatal(1,"X single port conflict");
`endif
endmodule
