// SPDX-License-Identifier: MIT
// Optional 45 nm mapping for the P8 FC1 core. Keep the outward-facing
// 16-bit lane order and both page ports. Only merge same-address lanes.
module fc1_word #(parameter AW=10, DW=32) (
  input wire clk,rst_n,wr,rd,
  input wire [AW-1:0] wr_addr,rd_addr,
  input wire [DW-1:0] data,
  output wire [DW-1:0] q
);
  reg en,we;
  reg [AW-1:0] a;
  reg [DW-1:0] d;
  // Preserve the falling-edge request / rising-edge memory interface.
  always @(negedge clk or negedge rst_n)
    if (!rst_n) begin en<=0; we<=0; end
    else begin en<=wr||rd; we<=wr; end
  always @(negedge clk) begin
    if (rst_n && (wr||rd)) a<=wr ? wr_addr : rd_addr;
    if (rst_n && wr) d<=data;
  end

  generate
    if (AW==10 && DW==32) begin: x
      fakeram45_1024x32 ram(.clk(clk),.ce_in(en),.we_in(we),.addr_in(a),
        .wd_in(d),.w_mask_in(32'hffffffff),.rd_out(q));
    end else if (AW==6 && DW==32) begin: w
      fakeram45_64x32 ram(.clk(clk),.ce_in(en),.we_in(we),.addr_in(a),
        .wd_in(d),.w_mask_in(32'hffffffff),.rd_out(q));
    end else if (AW==7 && DW==64) begin: y
      fakeram45_128x64 ram(.clk(clk),.ce_in(en),.we_in(we),.addr_in(a),
        .wd_in(d),.w_mask_in(64'hffffffffffffffff),.rd_out(q));
    end else begin: unsupported
      bad_sram_geometry stop();
    end
  endgenerate
`ifndef SYNTHESIS
  always @(negedge clk)
    if (rst_n && wr && rd) $fatal(1,"FC1 single-port collision %m");
`endif
endmodule

module fc1_read_tag(input wire clk,rst_n,rd_en,output reg rd_valid);
  reg sampled;
  always @(negedge clk or negedge rst_n)
    if (!rst_n) sampled<=0; else sampled<=rd_en;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) rd_valid<=0; else rd_valid<=sampled;
endmodule

module kwt43_xram(
  input wire clk,rst_n,wr_en,input wire [4:0] wr_block,input wire [5:0] wr_k,
  input wire [63:0] wr_data,input wire rd_en,input wire [3:0] rd_tile,input wire [5:0] rd_k,
  output wire rd_valid,output wire [127:0] rd_data
);
  // Four consecutive rows per write. Block 24 contains only rows 96..98.
  // Write a literal zero into the spare half holding padding row 99.
  wire [63:0] valid_rows={wr_block==24 ? 16'b0 : wr_data[63:48],wr_data[47:0]};
  genvar i;
  generate for (i=0;i<4;i=i+1) begin: pair
    fc1_word #(.AW(10),.DW(32)) bank(
      .clk(clk),.rst_n(rst_n),.wr(wr_en && wr_block[0]==i/2),.rd(rd_en),
      .wr_addr({wr_block[4:1],wr_k}),.rd_addr({rd_tile,rd_k}),
      .data(valid_rows[32*(i%2)+:32]),.q(rd_data[32*i+:32]));
  end endgenerate
  fc1_read_tag tag(clk,rst_n,rd_en,rd_valid);
endmodule

module kwt43_wram(
  input wire clk,rst_n,wr_en,input wire [1:0] wr_quad,input wire [5:0] wr_k,
  input wire [63:0] wr_data,input wire rd_en,input wire [5:0] rd_k,
  output wire rd_valid,output wire [255:0] rd_data
);
  // Two pairs per write quad. Both weight pages remain independent.
  genvar i;
  generate for (i=0;i<8;i=i+1) begin: pair
    fc1_word #(.AW(6),.DW(32)) bank(
      .clk(clk),.rst_n(rst_n),.wr(wr_en && wr_quad==i/2),.rd(rd_en),
      .wr_addr(wr_k),.rd_addr(rd_k),
      .data(wr_data[32*(i%2)+:32]),.q(rd_data[32*i+:32]));
  end endgenerate
  fc1_read_tag tag(clk,rst_n,rd_en,rd_valid);
endmodule

module kwt43_yram(
  input wire clk,rst_n,wr_en,wr_page,input wire [6:0] wr_row,input wire [255:0] wr_data,
  input wire rd_en,rd_page,input wire [6:0] rd_row,output wire [255:0] rd_data
);
  reg selected,read_sampled,page_sampled;
  wire [255:0] q[0:1];
  always @(negedge clk or negedge rst_n)
    if (!rst_n) read_sampled<=0; else read_sampled<=rd_en;
  always @(negedge clk) if (rst_n && rd_en) page_sampled<=rd_page;
  always @(posedge clk) if (read_sampled) selected<=page_sampled;
  genvar p,i;
  generate for (p=0;p<2;p=p+1) begin: page
    for (i=0;i<4;i=i+1) begin: quad
      fc1_word #(.AW(7),.DW(64)) bank(
        .clk(clk),.rst_n(rst_n),.wr(wr_en && wr_page==p),.rd(rd_en && rd_page==p),
        .wr_addr(wr_row),.rd_addr(rd_row),
        .data(wr_data[64*i+:64]),.q(q[p][64*i+:64]));
    end
  end endgenerate
  assign rd_data=q[selected];
endmodule
