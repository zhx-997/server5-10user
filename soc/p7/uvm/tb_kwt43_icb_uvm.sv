`timescale 1ns/1ps
// UVM 顶层：用于 VCS/Xcelium 等完整 UVM 仿真器，不在 Icarus Verilog 中编译。
module tb_kwt43_icb_uvm;
  import uvm_pkg::*;
  `include "uvm_macros.svh"
  import kwt_icb_uvm_pkg::*;
  import kwt_icb_test_pkg::*;

  logic clk = 0;
  always #3.333333 clk = ~clk;

  kwt_icb_if vif(clk);

  // 随机 ready/valid 从端模型：只驱动 ICB 接口，不访问 DUT 内部状态。
  logic cmd_ready_rand = 0, rsp_valid_rand = 0, rsp_err_rand = 0;
  logic [31:0] rsp_data_rand = 0;
  int unsigned rsp_delay_q = 0;
  bit rsp_busy = 0;
  wire cmd_fire = vif.cmd_valid && vif.cmd_ready;
  assign vif.cmd_ready = vif.rst_n && cmd_ready_rand;
  assign vif.rsp_valid = vif.rst_n && rsp_valid_rand;
  assign vif.rsp_rdata = rsp_data_rand;
  assign vif.rsp_err   = rsp_err_rand;

  always @(posedge clk or negedge vif.rst_n) begin
    if (!vif.rst_n) begin
      cmd_ready_rand <= 0; rsp_valid_rand <= 0; rsp_busy <= 0; rsp_delay_q <= 0;
    end else begin
      cmd_ready_rand <= $urandom_range(0, 3) != 0;
      if (cmd_fire) begin
        rsp_busy <= 1;
        rsp_delay_q <= $urandom_range(0, 6);
        rsp_data_rand <= vif.cmd_addr ^ vif.cmd_wdata ^ 32'h95a371c2;
        rsp_err_rand <= vif.cmd_addr[4];
      end
      if (rsp_busy && rsp_delay_q == 0 && !rsp_valid_rand) begin
        rsp_valid_rand <= 1;
      end else if (rsp_valid_rand && vif.rsp_ready) begin
        rsp_valid_rand <= 0; rsp_busy <= 0;
      end else if (rsp_delay_q != 0) begin
        rsp_delay_q <= rsp_delay_q - 1;
      end
    end
  end

  kwt43_icb_master dut(
    .clk(clk), .rst_n(vif.rst_n),
    .req_valid(vif.req_valid), .req_ready(vif.req_ready),
    .req_addr(vif.req_addr), .req_wdata(vif.req_wdata), .req_read(vif.req_read),
    .ret_valid(vif.ret_valid), .ret_ready(vif.ret_ready),
    .ret_rdata(vif.ret_rdata), .ret_err(vif.ret_err),
    .cmd_valid(vif.cmd_valid), .cmd_ready(vif.cmd_ready),
    .cmd_addr(vif.cmd_addr), .cmd_wdata(vif.cmd_wdata), .cmd_read(vif.cmd_read), .cmd_size(vif.cmd_size),
    .rsp_valid(vif.rsp_valid), .rsp_ready(vif.rsp_ready),
    .rsp_rdata(vif.rsp_rdata), .rsp_err(vif.rsp_err), .idle(vif.idle)
  );

  kwt_icb_assertions u_assert(
    .clk(clk), .rst_n(vif.rst_n),
    .req_valid(vif.req_valid), .req_ready(vif.req_ready), .req_read(vif.req_read),
    .req_addr(vif.req_addr), .req_wdata(vif.req_wdata),
    .cmd_valid(vif.cmd_valid), .cmd_ready(vif.cmd_ready), .cmd_read(vif.cmd_read),
    .cmd_addr(vif.cmd_addr), .cmd_wdata(vif.cmd_wdata), .cmd_size(vif.cmd_size),
    .rsp_valid(vif.rsp_valid), .rsp_ready(vif.rsp_ready),
    .ret_valid(vif.ret_valid), .ret_ready(vif.ret_ready), .ret_err(vif.ret_err),
    .ret_rdata(vif.ret_rdata), .idle(vif.idle)
  );

  // 返回 ready 随机反压，复位期间撤销。
  always @(negedge clk) begin
    if (!vif.rst_n) vif.ret_ready <= 0;
    else vif.ret_ready <= ($urandom_range(0, 3) == 0);
  end

  initial begin
    vif.rst_n = 0;
    vif.req_valid = 0; vif.req_addr = 0; vif.req_wdata = 0; vif.req_read = 0; vif.ret_ready = 0;
    uvm_config_db#(virtual kwt_icb_if)::set(null, "*", "vif", vif);
    fork
      begin
        repeat (4) @(negedge clk);
        vif.rst_n = 1;
      end
    join_none
    run_test("kwt_icb_test");
  end
endmodule
