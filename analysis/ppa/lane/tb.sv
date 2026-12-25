`timescale 1fs/1fs
module tb;
  reg clk=0,rst_n=0,clear=0,in_valid=0,in_last=0;
  reg signed [15:0] in_x=0,in_w=0;
  wire out_valid,out_last;
  wire signed [31:0] out_product;
  aligned dut(.*);
  always #3333333 clk=~clk;
  reg [31:0] pairs[0:6143];
  reg signed [31:0] golden[0:3];
  reg [3:0] flags=0,tails=0;
  integer i,n=0;
  always @(posedge clk) begin
    flags={flags[2:0],in_valid};
    tails={tails[2:0],in_last};
    golden[3]=golden[2]; golden[2]=golden[1]; golden[1]=golden[0];
    golden[0]=in_x*in_w;
    #1000;
    if ({out_valid,out_last}!=={flags[3],tails[3]}) $fatal(1,"tags");
    if (out_valid) begin
      if (out_product!==golden[3] || ^out_product===1'bx) $fatal(1,"product %d",n);
      n=n+1;
    end
  end
  initial begin
    $readmemh("pairs.hex",pairs);
    repeat(3) @(negedge clk);
    $dumpfile("gate.vcd");
    $dumpvars(0,tb.dut);
    rst_n=1;
    for (i=0;i<6144;i=i+1) begin
      {in_x,in_w}=pairs[i]; in_valid=1; in_last=(i%64==63);
      @(negedge clk);
    end
    in_valid=0; in_last=0;
    repeat(4) @(negedge clk);
    if (n!=6144) $fatal(1,"product count");
    $display("LANE_CHECKED %0d",n);
    $finish;
  end
endmodule
