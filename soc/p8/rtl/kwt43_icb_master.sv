// SPDX-License-Identifier: MIT
// One outstanding ICB command. Fall-through launch and elastic return.
// A delayed reply goes straight to the consumer unless it is stalled.
// Capture same-cycle replies so that even a zero-latency target works
// with the descriptor/header FSMs which wait one cycle before taking data.
module kwt43_icb_master (
  input wire clk,rst_n,req_valid,output wire req_ready,
  input wire [31:0] req_addr,req_wdata,input wire req_read,
  output wire ret_valid,input wire ret_ready,output wire [31:0] ret_rdata,
  output wire ret_err,cmd_valid,input wire cmd_ready,
  output wire [31:0] cmd_addr,cmd_wdata,output wire cmd_read,output wire [1:0] cmd_size,
  input wire rsp_valid,output wire rsp_ready,input wire [31:0] rsp_rdata,input wire rsp_err,
  output wire idle
);
  localparam EMPTY=0, SEND=1, WAIT_RSP=2, HOLD_RSP=3;
  reg [1:0] state;
  reg [31:0] addr_q,data_q,response_q;
  reg read_q,error_q;
  wire bypass = state==WAIT_RSP && rsp_valid;
  assign ret_valid = rst_n && (state==HOLD_RSP || bypass);
  assign ret_rdata = bypass ? rsp_rdata : response_q;
  assign ret_err = bypass ? rsp_err : error_q;
  wire retire = ret_valid && ret_ready;
  assign req_ready = rst_n && (state==EMPTY || (retire && !ret_err));
  wire accept = req_valid && req_ready;
  // A delayed reply belongs to the old command. It can release the
  // single slot and launch its successor on the same edge. If blocked,
  // the accepted payload remains in the SEND registers until cmd_ready.
  // Keep HOLD_RSP isolated from a simultaneous zero-latency reply.
  wire launch = accept && (state==EMPTY || state==WAIT_RSP);
  assign cmd_valid = (rst_n && state==SEND) || launch;
  assign cmd_addr = launch ? req_addr : addr_q;
  assign cmd_wdata = launch ? req_wdata : data_q;
  assign cmd_read = launch ? req_read : read_q;
  assign cmd_size = 2'b10;
  assign rsp_ready = rst_n && (state==SEND || state==WAIT_RSP ||
                                 (state==EMPTY && req_valid));
  assign idle = state==EMPTY;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) state <= EMPTY;
    else if (retire) begin
      if (!accept) state <= EMPTY;
      else state <= (launch && cmd_ready) ? WAIT_RSP : SEND;
    end
    else case (state)
      EMPTY: if (accept) begin
        if (!cmd_ready) state <= SEND;
        else state <= rsp_valid ? HOLD_RSP : WAIT_RSP;
      end
      SEND: if (cmd_ready) state <= rsp_valid ? HOLD_RSP : WAIT_RSP;
      WAIT_RSP: if (rsp_valid) state <= HOLD_RSP;
      HOLD_RSP: state <= HOLD_RSP;
      default: state <= EMPTY;
    endcase
  end
  always @(posedge clk) begin
    if (accept) begin
      addr_q <= req_addr;
      data_q <= req_wdata;
      read_q <= req_read;
    end
    if (rsp_valid && rsp_ready && !retire) begin
      response_q <= rsp_rdata;
      error_q <= rsp_err;
    end
  end
`ifndef SYNTHESIS
  always @(posedge clk) if (rst_n && (state==SEND || state==EMPTY) && rsp_ready && rsp_valid && !cmd_ready)
    $fatal(1,"ICB_RESPONSE_BEFORE_COMMAND");
`endif
endmodule
