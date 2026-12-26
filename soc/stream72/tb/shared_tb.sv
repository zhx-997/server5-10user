// Exercise the real single-port memory with continuous commands, response
// stalls, partial writes, invalid addresses and a reset with a held reply.
`timescale 1ns/1ps
module shared_tb;
  localparam integer DEPTH=131072;
  localparam integer TRANSACTIONS=3*DEPTH+32768;
  localparam [31:0] BASE=32'ha0000000;
  bit clk,rst_n,cmd_valid,cmd_read,rsp_ready;
  reg [31:0] cmd_addr,cmd_wdata;
  reg [3:0] cmd_wmask;
  wire cmd_ready,rsp_valid,rsp_err;
  wire [31:0] rsp_rdata;
  kwt_shared_sram dut(.*);
  always #5 clk=~clk;
  reg [31:0] reference_data[0:DEPTH-1];
  reg [31:0] expected;
  bit pending,fault;
  integer sent=0,returned=0,immediate=0,stalled=0,errors=0;
  integer n=0,index,wait_count=0;
  bit issue,retire,bad;

  initial begin
    repeat(2) @(negedge clk);
    rst_n=1;
    cmd_valid=1; cmd_addr=BASE; cmd_wmask=15; cmd_wdata=32'hbeef1234;
    @(negedge clk);
    if(!rsp_valid || rsp_err || cmd_ready) $fatal(1,"held write");
    rst_n=0; cmd_valid=0;
    #1;
    if(rsp_valid || cmd_ready) $fatal(1,"reset with pending response");
    @(negedge clk);
    rst_n=1; cmd_read=1; cmd_valid=1; rsp_ready=1;
    @(negedge clk);
    cmd_valid=0;
    if(!rsp_valid || rsp_err || rsp_rdata!==32'hbeef1234) $fatal(1,"committed write lost at reset");
    @(negedge clk);
    while(sent<TRANSACTIONS || pending) begin
      cmd_valid=sent<TRANSACTIONS;
      if(cmd_valid && wait_count==0) begin
        if(sent<DEPTH) begin
          cmd_read=0; cmd_addr=BASE+4*sent; cmd_wmask=15;
          cmd_wdata=32'h5ab38241^(sent*32'h39df401b);
        end else if(sent<2*DEPTH || sent>=2*DEPTH+32768) begin
          cmd_read=1; cmd_addr=BASE+4*(sent<2*DEPTH ? sent-DEPTH : sent-2*DEPTH-32768);
          cmd_wmask=0;
        end else begin
          cmd_read=sent[4]; cmd_addr=BASE+4*($urandom%DEPTH);
          if(sent%31==0) cmd_addr=cmd_addr+4*DEPTH;
          cmd_wmask=sent[3:0]; cmd_wdata=$urandom;
        end
      end
      rsp_ready=sent<DEPTH || sent>=2*DEPTH+32768 || ($urandom%4==0);
      #1;
      issue=cmd_valid && cmd_ready;
      retire=rsp_valid && rsp_ready;
      if(pending) begin
        if(!rsp_valid || cmd_ready || rsp_rdata!==expected || rsp_err!==fault)
          $fatal(1,"changed response or accepted second command at %0d",sent);
        if(retire) pending=0;
        else stalled++;
      end else if(issue) begin
        index=cmd_addr[18:2];
        bad=cmd_addr[31:19]!=BASE[31:19];
        expected=cmd_read && !bad ? reference_data[index] : 0;
        fault=bad;
        if(cmd_read && rsp_valid) $fatal(1,"asynchronous read");
        if(!cmd_read) begin
          if(!rsp_valid || rsp_err!==bad || rsp_rdata!==0) $fatal(1,"write response");
          if(retire) immediate++;
          if(!bad) for(integer b=0;b<4;b++) if(cmd_wmask[b])
            reference_data[index][8*b+:8]=cmd_wdata[8*b+:8];
        end
        pending=!retire;
      end else if(rsp_valid || cmd_valid) $fatal(1,"unexpected idle interface");
      if(issue) sent++;
      if(retire) begin returned++; if(rsp_err) errors++; end
      wait_count=cmd_valid && !issue ? wait_count+1 : 0;
      n++;
      if(n==DEPTH && immediate!=DEPTH) $fatal(1,"write stream lost a cycle");
      if(n>3000000) $fatal(1,"timeout");
      @(negedge clk);
    end
    cmd_valid=0;
    #1;
    if(rsp_valid || sent!=returned || stalled==0 || errors==0) $fatal(1,"coverage");
    $display("SHARED_PASS commands=%0d replies=%0d immediate=%0d stalls=%0d errors=%0d",
             sent,returned,immediate,stalled,errors);
    $finish;
  end
endmodule
