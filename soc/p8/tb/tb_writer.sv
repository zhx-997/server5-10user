// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module tb_writer;
  reg clk=0, rst_n=0, start=0, ready=0, response=0, fail=0;
  always #5 clk=~clk;
  reg [3:0] group_id;
  wire done, request, take, rd;
  wire [1:0] error;
  wire [31:0] addr, data;
  wire [6:0] row;
  reg [255:0] q;
  localparam [31:0] BASE=32'ha0018000;
  kwt43_writer dut(.clk(clk),.rst_n(rst_n),.start(start),.group_index(group_id),
    .yb(BASE),.done(done),.error(error),.mem_valid(request),.addr(addr),.wdata(data),
    .mem_ready(ready),.ret_valid(response),.ret_err(fail),.ret_ready(take),
    .y_read(rd),.y_addr(row),.y_vector(q));
  function automatic [31:0] sample(input integer index);
    sample={16'h8000+index[15:0],16'hffff-index[15:0]};
  endfunction
  always @(posedge clk) if(rd)
    for(integer i=0;i<8;i=i+1) q[i*32+:32]<=sample(128*row+8*group_id+i);
  integer issued,retired,delay_count,word_index,cycles;
  task automatic run_group(input integer g, input integer error_at);
    group_id=g; start=1; issued=0; retired=0; delay_count=0; cycles=0;
    @(negedge clk); start=0;
    while(!done) begin
      cycles=cycles+1;
      if(cycles>5000) $fatal(1,"timeout");
      response=(issued>retired && delay_count==0);
      fail=response && retired==error_at;
      ready=(issued==retired || (response && !fail)) && (cycles%5!=0);
      #1;
      if(request) begin
        word_index=128*(issued/8)+8*g+(issued%8);
        if(issued>=792 || addr!==(BASE+4*word_index) || data!==sample(word_index))
          $fatal(1,"bad transfer %d %h %h",issued,addr,data);
      end
      if(response && !take) $fatal(1,"response refused");
      if(response) retired=retired+1;
      if(delay_count>0) delay_count=delay_count-1;
      if(ready && request) begin
        delay_count=issued%4; issued=issued+1;
      end
      @(negedge clk);
    end
    if(issued!=retired || issued!=(error_at<0 ? 792 : error_at+1) ||
       error!==(error_at<0 ? 2'd0 : 2'd3)) $fatal(1,"bad completion");
    response=0; fail=0; ready=0; @(negedge clk);
  endtask
  initial begin
    repeat(2) @(negedge clk); rst_n=1;
    run_group(4,0); run_group(1,62); run_group(15,791);
    for(integer g=0;g<16;g=g+1) run_group(g,-1);
    $display("P8_WRITER_PASS words=12672 errors=3"); $finish;
  end
endmodule
