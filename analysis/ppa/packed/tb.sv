// SPDX-License-Identifier: MIT
// Compare only valid words. The original SRAM leaves padding uninitialized.
module tb;
  reg clk=0,rst_n=0;
  always #5 clk=~clk;
  reg xw=0,xr=0,ww=0,wr=0,yw=0,yr=0,wp=0,rp=0;
  reg [4:0] block;
  reg [3:0] tile;
  reg [1:0] quad;
  reg [5:0] xk,wk;
  reg [6:0] row,rr;
  reg [63:0] xd,wd;
  reg [255:0] yd;
  wire xv,xv0,wv,wv0;
  wire [127:0] x,x0;
  wire [255:0] w,w0,y,y0;
  kwt43_xram ux(clk,rst_n,xw,block,xk,xd,xr,tile,xk,xv,x);
  ref_xram rx(clk,rst_n,xw,block,xk,xd,xr,tile,xk,xv0,x0);
  kwt43_wram uw(clk,rst_n,ww,quad,wk,wd,wr,wk,wv,w);
  ref_wram rw(clk,rst_n,ww,quad,wk,wd,wr,wk,wv0,w0);
  kwt43_yram uy(clk,rst_n,yw,wp,row,yd,yr,rp,rr,y);
  ref_yram ry(clk,rst_n,yw,wp,row,yd,yr,rp,rr,y0);
  integer i,j,xc=0,wc=0,yc=0;
  task tick;
    begin
      @(negedge clk); @(posedge clk); #1;
      if (xv!==xv0 || wv!==wv0 || xv!==(rst_n&&xr) || wv!==(rst_n&&wr))
        $fatal(1,"read tag");
      if (xv) begin
        for (j=0;j<8;j=j+1) if (tile*8+j<99) begin
          if (x[j*16+:16]!==x0[j*16+:16] || ^x[j*16+:16]===1'bx)
            $fatal(1,"X tile=%0d k=%0d lane=%0d",tile,xk,j);
          xc=xc+1;
        end
        if (tile==12 && x[63:48]!==0) $fatal(1,"X padding row");
      end
      if (wv) begin
        if (w!==w0 || ^w===1'bx) $fatal(1,"W k=%0d",wk);
        wc=wc+16;
      end
      if (rst_n && yr) begin
        if (y!==y0 || ^y===1'bx) $fatal(1,"Y page=%0d row=%0d",rp,rr);
        yc=yc+16;
      end
    end
  endtask
  initial begin
    tick; rst_n=1;
    if ($test$plusargs("CONFLICT")) begin
      yw=1; yr=1; wp=0; rp=0; tick; $finish;
    end
    for (i=0;i<1600;i=i+1) begin
      xw=1; block=i/64; xk=i%64; xd={$urandom,$urandom};
      ww=i<256; quad=i/64; wk=i%64; wd={$urandom,$urandom};
      yw=i<198; wp=i%2; row=i/2; yd={$urandom,$urandom,$urandom,$urandom,
                                      $urandom,$urandom,$urandom,$urandom};
      tick;
    end
    xw=0; ww=0; yw=0;
    for (i=0;i<832;i=i+1) begin
      xr=1; tile=i/64; xk=i%64;
      wr=i<64; wk=i%64;
      yr=i<198; rp=i%2; rr=i/2;
      tick;
    end
    if (xc!=6336 || wc!=1024 || yc!=3168) $fatal(1,"incomplete sweep");
    // Concurrent Y-page writes, random bubbles and reset in mid-stream.
    for (i=0;i<2048;i=i+1) begin
      xr=$urandom; tile=$urandom_range(12); xk=$urandom;
      wr=$urandom; ww=!wr; quad=$urandom; wk=$urandom; wd={$urandom,$urandom};
      yr=$urandom; yw=$urandom; rp=$urandom; wp=!rp;
      row=$urandom_range(98); rr=$urandom_range(98);
      yd={$urandom,$urandom,$urandom,$urandom,$urandom,$urandom,$urandom,$urandom};
      rst_n=(i%101)!=0; tick;
    end
    rst_n=1; xr=0; wr=0; ww=0; yw=0; yr=1;
    for (i=0;i<198;i=i+1) begin rp=i%2; rr=i/2; tick; end
    $display("PASS_PACKED X=%0d W=%0d Y=%0d 16-bit comparisons",xc,wc,yc);
    $finish;
  end
endmodule
