// SPDX-License-Identifier: MIT
// A write is accepted on the rising edge that commits the byte enables.
// Return its status at the same edge, or retain it until the master accepts.
// For reads, the SRAM's synchronous output holds the data during a stall.
module kwt_shared_sram (
  input wire clk, rst_n, cmd_valid, cmd_read,
  output wire cmd_ready,
  input wire [31:0] cmd_addr, cmd_wdata,
  input wire [3:0] cmd_wmask,
  output wire rsp_valid, rsp_err,
  input wire rsp_ready,
  output wire [31:0] rsp_rdata
);
  reg pending, read_q, error_q;
  wire valid_address = cmd_addr[31:19] == 13'h1400;
  assign cmd_ready = rst_n && !pending;
  wire accept = cmd_valid && cmd_ready;
  wire write_now = accept && !cmd_read;
  wire [31:0] data_q;
  assign rsp_valid = rst_n && (pending || write_now);
  assign rsp_err = rsp_valid && (pending ? error_q : !valid_address);
  assign rsp_rdata = rst_n && pending && read_q && !error_q ? data_q : 32'b0;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      pending <= 0;
      read_q <= 0;
      error_q <= 0;
    end else if (accept) begin
      pending <= cmd_read || !rsp_ready;
      read_q <= cmd_read;
      error_q <= !valid_address;
    end else if (pending && rsp_ready) begin
      pending <= 0;
    end
  end

  kwt_banked_sram #(.DW(32), .AW(17)) u_storage (
    .clk(clk), .rst_n(rst_n), .cs(accept && valid_address), .we(!cmd_read),
    .addr(cmd_addr[18:2]), .din(cmd_wdata), .wem(cmd_wmask), .dout(data_q)
  );
endmodule
