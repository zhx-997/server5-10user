`timescale 1ns/1ps
module tb_mul_fc1;
  reg clk=0,rst_n=0,clear=0,in_valid=0,in_last=0;
  reg signed [15:0] in_x=0,in_w=0;
  wire out_valid,out_last;
  wire signed [31:0] out_product;
  kwt_mul16_pipe dut(.*);
  always #5 clk=~clk;

  reg [3:0] val=0, tail=0;
  reg signed [31:0] refp[0:3];
  integer checked=0, issued=0, dropped=0;
  always @(posedge clk) begin
    if (!rst_n || clear) begin
      dropped=dropped+val[0]+val[1]+val[2];
      val=0; tail=0;
    end else begin
      issued=issued+in_valid;
      val={val[2:0],in_valid}; tail={tail[2:0],in_valid && in_last};
      refp[3]=refp[2]; refp[2]=refp[1]; refp[1]=refp[0];
      refp[0]=in_x*in_w;
    end
    #1;
    if ({out_valid,out_last} !== {val[3],tail[3]}) $fatal(1,"BAD_TAG");
    if (val[3]) begin
      if (out_product !== refp[3]) $fatal(1,"PRODUCT %d %d",out_product,refp[3]);
      checked=checked+1;
    end
  end
  integer i,j,seed=103;
  reg signed [15:0] limits[0:5];
  initial begin
    limits[0]=-32768; limits[1]=-8; limits[2]=0; limits[3]=8;
    limits[4]=32760; limits[5]=-16384;
    repeat(3) @(negedge clk);
    rst_n=1;
    for (j=0;j<6;j=j+1) begin
      for (i=0;i<32768;i=i+1) begin
        in_x=i<<1; in_w=limits[j]; in_valid=1; in_last=(i%64==63);
        @(negedge clk);
      end
      for (i=0;i<8192;i=i+1) begin
        in_w=i<<3; in_x=limits[j]; in_valid=1; in_last=(i%64==63);
        @(negedge clk);
      end
    end
    for(i=0;i<100000;i=i+1) begin
      in_x=$random(seed) & 16'hfffe; in_w=$random(seed) & 16'hfff8;
      in_valid=($random(seed)&7)!=0; in_last=($random(seed)&31)==0;
      clear=(i%257==20); rst_n=(i%1021!=57);
      @(negedge clk);
    end
    in_valid=0; clear=0; rst_n=1;
    repeat(6) @(negedge clk);
    if (issued!=checked+dropped || checked<320000 || dropped==0) $fatal(1,"COUNT");
    $display("FC1_MUL_PASS checked=%0d flushed=%0d",checked,dropped);
    $finish;
  end
endmodule
