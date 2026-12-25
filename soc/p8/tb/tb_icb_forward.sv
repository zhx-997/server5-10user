`timescale 1ns/1ps
// A pipelined slave can retire a registered reply and take a new
// command together. Exercise that case independently of the SoC arbiter.
module tb_icb_forward;
  reg clk=0, rst_n=0, req_valid=0, ret_ready=1;
  reg [31:0] req_addr=0, req_wdata=0, rsp_rdata=0;
  reg req_read=0, cmd_ready=1, rsp_valid=0, rsp_err=0;
  wire req_ready, ret_valid, ret_err, cmd_valid, cmd_read, rsp_ready, idle;
  wire [31:0] ret_rdata, cmd_addr, cmd_wdata;
  wire [1:0] cmd_size;
  kwt43_icb_master dut(.*);
  always #5 clk=~clk;

  task automatic payload(input integer i);
    begin req_addr=i*4; req_read=i[0]; req_wdata=~i; end
  endtask
  task automatic check_cmd(input integer i);
    if ({cmd_valid,cmd_read,cmd_addr,cmd_wdata,cmd_size} !==
        {1'b1,i[0],i[29:0],2'b00,~i,2'b10}) $fatal(1,"BAD_CMD %d",i);
  endtask
  initial begin
    repeat(3) @(negedge clk);
    rst_n=1; req_valid=1;
    for (integer i=0;i<64;i=i+1) begin
      payload(i); rsp_valid=(i!=0); rsp_rdata=100+i-1;
      @(posedge clk);
      check_cmd(i);
      if ({req_ready,rsp_ready,ret_valid} !== {2'b11,i!=0}) $fatal(1,"BUBBLE %d",i);
      if (i!=0 && (ret_err!==0 || ret_rdata!==100+i-1)) $fatal(1,"BAD_REPLY");
      @(negedge clk);
    end
    // Command 64 is accepted internally but the bus blocks it.
    payload(64); rsp_rdata=163; cmd_ready=0;
    @(posedge clk); check_cmd(64);
    if ({req_ready,ret_valid,rsp_ready}!==3'b111 || ret_rdata!==163) $fatal(1,"BLOCK");
    @(negedge clk); payload(65); rsp_valid=0;
    repeat(4) begin
      @(posedge clk); check_cmd(64);
      if ({req_ready,ret_valid}!==2'b00) $fatal(1,"DOUBLE_ACCEPT");
      @(negedge clk);
    end
    cmd_ready=1;
    @(posedge clk); check_cmd(64);
    @(negedge clk); rsp_valid=1; rsp_err=1; rsp_rdata=164;
    @(posedge clk);
    if ({req_ready,cmd_valid,ret_valid,ret_err,rsp_ready}!==5'b00111 ||
        ret_rdata!==164) $fatal(1,"ERROR_BYPASSED");
    @(negedge clk); rsp_valid=0; req_valid=0; rsp_err=0;
    @(posedge clk);
    if ({idle,cmd_valid,ret_valid}!==3'b100) $fatal(1,"ORPHAN");
    $display("ICB_FORWARD_PASS consecutive=64 stalled=1 error=1");
    $finish;
  end
  initial begin #2000; $fatal(1,"TIMEOUT"); end
endmodule
