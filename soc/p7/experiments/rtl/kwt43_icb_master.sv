// SPDX-License-Identifier: MIT
// 单事务 ICB 主机：应答在到达当拍直接交付给消费者，省去 HOLD_RSP 等待拍。
// 外部协议与端口保持原版；仅在消费者同拍就绪时走直通路径，否则仍锁存到 HOLD_RSP。
module kwt43_icb_master (
  input wire clk,rst_n,req_valid,output wire req_ready,
  input wire [31:0] req_addr,req_wdata,input wire req_read,
  output wire ret_valid,input wire ret_ready,output wire [31:0] ret_rdata,
  output wire ret_err,cmd_valid,input wire cmd_ready,
  output wire [31:0] cmd_addr,cmd_wdata,output wire cmd_read,output wire [1:0] cmd_size,
  input wire rsp_valid,output wire rsp_ready,input wire [31:0] rsp_rdata,input wire rsp_err,
  output wire idle
);
  localparam EMPTY=0,SEND=1,WAIT_RSP=2,HOLD_RSP=3;
  reg [1:0] state;
  reg [31:0] addr_q,data_q,response_q;
  reg read_q,error_q;
  wire accept=req_valid&&req_ready;
  wire command=cmd_valid&&cmd_ready;
  wire response=rsp_valid&&rsp_ready;
  // 应答到达当拍消费者已就绪：直接完成返回握手，成功时可同拍接收下一笔请求。
  // ret_valid 仅在消费者已就绪时随应答同拍给出，未就绪时保持原版 HOLD_RSP 时序。
  wire direct=response&&ret_ready;
  wire retiring=state==HOLD_RSP && ret_ready && !error_q;
  assign req_ready=rst_n&&(state==EMPTY || retiring || (direct&&!rsp_err));
  assign cmd_valid=rst_n&&state==SEND;
  assign cmd_addr=addr_q;
  assign cmd_wdata=data_q;
  assign cmd_read=read_q;
  assign cmd_size=2'b10;
  assign rsp_ready=rst_n&&(state==SEND||state==WAIT_RSP);
  assign ret_valid=rst_n&&(state==HOLD_RSP || direct);
  assign ret_rdata=state==HOLD_RSP?response_q:rsp_rdata;
  assign ret_err=state==HOLD_RSP?error_q:rsp_err;
  assign idle=state==EMPTY;
  always @(posedge clk or negedge rst_n)begin
    if(!rst_n)state<=EMPTY;
    else case(state)
      EMPTY:if(accept)state<=SEND;
      SEND:if(command)begin
             if(response)state<=direct?(accept?SEND:EMPTY):HOLD_RSP;
             else state<=WAIT_RSP;
           end
      WAIT_RSP:if(response)state<=direct?(accept?SEND:EMPTY):HOLD_RSP;
      HOLD_RSP:if(ret_ready)state<=accept?SEND:EMPTY;
      default:state<=EMPTY;
    endcase
  end
  always @(posedge clk)begin
    if(accept)begin addr_q<=req_addr;data_q<=req_wdata;read_q<=req_read;end
    if(response)begin response_q<=rsp_rdata;error_q<=rsp_err;end
  end
`ifndef SYNTHESIS
  always @(posedge clk)if(rst_n&&state==SEND&&response&&!command)
    $fatal(1,"ICB_RESPONSE_BEFORE_COMMAND");
`endif
endmodule
