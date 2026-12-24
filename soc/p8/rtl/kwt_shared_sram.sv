// One synchronous 512 KiB SystemBus port. The macro's registered read
// output is the response register. A stall keeps CE inactive on all banks.
module kwt_shared_sram (
  input wire clk, rst_n, cmd_valid, cmd_read,
  output wire cmd_ready,
  input wire [31:0] cmd_addr, cmd_wdata,
  input wire [3:0] cmd_wmask,
  output wire rsp_valid, rsp_err,
  input wire rsp_ready,
  output wire [31:0] rsp_rdata
);
  reg occupied, fault, read_q;
  wire in_range = cmd_addr[31:19] == 13'h1400;
  wire fire = cmd_valid && cmd_ready;
  wire [31:0] ram_q;
  assign cmd_ready = rst_n && (!occupied || rsp_ready);
  assign rsp_valid = rst_n && occupied;
  assign rsp_err = rsp_valid && fault;
  assign rsp_rdata = (rsp_valid && read_q && !fault) ? ram_q : 32'b0;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      occupied <= 0;
      fault <= 0;
      read_q <= 0;
    end else if (cmd_ready) begin
      occupied <= cmd_valid;
      if (cmd_valid) begin
        fault <= !in_range;
        read_q <= cmd_read;
      end
    end
  end
  kwt_banked_sram #(.DW(32), .AW(17)) u_storage (
    .clk(clk), .rst_n(rst_n), .cs(fire && in_range), .we(!cmd_read),
    .addr(cmd_addr[18:2]), .din(cmd_wdata), .wem(cmd_wmask), .dout(ram_q)
  );
endmodule
