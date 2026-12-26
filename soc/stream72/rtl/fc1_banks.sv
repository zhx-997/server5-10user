// SPDX-License-Identifier: MIT
// The SRAM samples at the rising edge. A read tag advances with its data.
// Scrub is exclusive and each physical address is cleared once.
module fc1_xram #(parameter ROWS=4)(
  input wire clk,rst_n,scrub,input wire [9:0] scrub_addr,
  input wire wr_en,input wire [4:0] wr_block,input wire [5:0] wr_k,
  input wire [63:0] wr_data,input wire rd_en,input wire [3:0] rd_tile,
  input wire [2:0] slice,input wire [5:0] rd_k,output reg rd_valid,output wire [127:0] rd_data
);
  for(genvar i=0;i<8;i=i+1) begin : stripe
    wire put=wr_en && wr_block[0]==i/4 && !(wr_block==24 && i==3);
    wire get=rd_en && slice==(i/ROWS)*ROWS && (rd_tile!=12 || i<3);
    wire [15:0] q;
    reg pad;
    always @(posedge clk) pad<=rd_tile==12 && i>=3;
    assign rd_data[16*i+:16]=pad ? 16'd0 : q;
    kwt_sp_ram #(.AW(10)) x(.clk(clk),.en(scrub||put||get),.we(scrub||put),
      .addr(scrub?scrub_addr:put?{wr_block[4:1],wr_k}:{rd_tile,rd_k}),
      .wdata(scrub?16'd0:wr_data[16*(i%4)+:16]),.rdata(q));
  end
  always @(posedge clk or negedge rst_n) if(!rst_n) rd_valid<=0; else rd_valid<=rd_en;
`ifndef SYNTHESIS
  always @(posedge clk) if(rst_n && ((rd_en&&wr_en)||(scrub&&(rd_en||wr_en))))
    $fatal(1,"X single port conflict");
`endif
endmodule

module fc1_wram(
  input wire clk,rst_n,scrub,input wire [9:0] scrub_addr,
  input wire wr_en,input wire [1:0] wr_quad,input wire [5:0] wr_k,
  input wire [63:0] wr_data,input wire rd_en,input wire [5:0] rd_k,
  output reg rd_valid,output wire [255:0] rd_data
);
  wire wipe=scrub && scrub_addr[9:7]==0;
  for(genvar i=0;i<16;i=i+1) begin : column
    wire put=wr_en && wr_quad==i/4;
    kwt_sp_ram #(.AW(7)) w(.clk(clk),.en(wipe||put||rd_en),.we(wipe||put),
      .addr(wipe?scrub_addr[6:0]:{1'b0,put?wr_k:rd_k}),
      .wdata(wipe?16'd0:wr_data[16*(i%4)+:16]),.rdata(rd_data[16*i+:16]));
  end
  always @(posedge clk or negedge rst_n) if(!rst_n) rd_valid<=0; else rd_valid<=rd_en;
`ifndef SYNTHESIS
  always @(posedge clk) if(rst_n && ((rd_en&&wr_en)||(scrub&&(rd_en||wr_en))))
    $fatal(1,"W single port conflict");
`endif
endmodule

module fc1_yram(
  input wire clk,rst_n,scrub,input wire [9:0] scrub_addr,
  input wire wr_en,wr_page,input wire [6:0] wr_row,input wire [255:0] wr_data,
  input wire rd_en,rd_page,input wire [6:0] rd_row,output wire [255:0] rd_data
);
  wire wipe=scrub && scrub_addr[9:7]==0;
  wire [255:0] q[0:1];
  reg selected;
  always @(posedge clk) if(rd_en) selected<=rd_page;
  for(genvar p=0;p<2;p=p+1) begin : page
    wire put=wr_en && wr_page==p;
    wire get=rd_en && rd_page==p;
    for(genvar i=0;i<16;i=i+1) begin : column
      kwt_sp_ram #(.AW(7)) y(.clk(clk),.en(wipe||put||get),.we(wipe||put),
        .addr(wipe?scrub_addr[6:0]:put?wr_row:rd_row),
        .wdata(wipe?16'd0:wr_data[16*i+:16]),.rdata(q[p][16*i+:16]));
    end
  end
  assign rd_data=q[selected];
`ifndef SYNTHESIS
  always @(posedge clk) if(rst_n && ((rd_en&&wr_en&&rd_page==wr_page)||(scrub&&(rd_en||wr_en))))
    $fatal(1,"Y single port conflict");
`endif
endmodule
