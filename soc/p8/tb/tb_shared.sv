// Single-port SRAM: byte masks, bank edges, response stalls, fault and reset.
`timescale 1ns/1ps
module tb_shared;
  reg clk=0, rst_n=0, cmd_valid=0, cmd_read=0, rsp_ready=0;
  reg [31:0] cmd_addr=0,cmd_wdata=0;
  reg [3:0] cmd_wmask=0;
  wire cmd_ready,rsp_valid,rsp_err;
  wire [31:0] rsp_rdata;
  kwt_shared_sram dut(.*);
  always #5 clk=~clk;
  localparam [31:0] A=32'ha0000000, B=32'ha007fffc;
  task automatic beat(input bit rd,input [31:0] a,d,input [3:0] m,
                      input bit err,input [31:0] expected);
    begin
      cmd_valid=1; cmd_read=rd; cmd_addr=a; cmd_wdata=d; cmd_wmask=m;
      rsp_ready=1;
      @(posedge clk);
      if(cmd_ready!==1) $fatal(1,"bus bubble");
      @(negedge clk);
      if({rsp_valid,rsp_err,rsp_rdata}!=={1'b1,err,expected})
        $fatal(1,"response addr=%h data=%h",a,rsp_rdata);
    end
  endtask
  initial begin
    repeat(3) @(negedge clk); rst_n=1;
    beat(0,A,32'h12345678,15,0,0);
    beat(0,B,32'h98765432,15,0,0);
    beat(0,A,32'hffeeddcc,5,0,0);
    beat(1,A,0,0,0,32'h12ee56cc);
    rsp_ready=0; cmd_addr=B;
    repeat(7) begin
      @(negedge clk);
      if(cmd_ready!==0 || rsp_valid!==1 || rsp_err!==0 || rsp_rdata!==32'h12ee56cc)
        $fatal(1,"stalled response changed");
    end
    beat(1,B,0,0,0,32'h98765432);
    beat(0,A+524288,32'hdeadbeef,15,1,0);
    beat(1,A,0,0,0,32'h12ee56cc);
    beat(1,A-4,0,0,1,0);
    rst_n=0; cmd_valid=0; rsp_ready=0;
    @(negedge clk);
    if({rsp_valid,cmd_ready}!==2'b00) $fatal(1,"reset");
    rst_n=1;
    @(negedge clk);
    if(rsp_valid!==0) $fatal(1,"replayed response");
    beat(1,B,0,0,0,32'h98765432);
    cmd_valid=0;
    @(negedge clk);
    if(rsp_valid!==0) $fatal(1,"duplicate response");
    $display("SHARED_SRAM_PASS turnover=1 stall=7 mask=5 faults=2 reset=1");
    $finish;
  end
endmodule
