`timescale 1ns/1ps
// KWT-1 加速器组件验证接口：覆盖 p7 kwt43_icb_master 的请求、命令与返回三个握手面。
interface kwt_icb_if(input logic clk);
  logic rst_n;
  logic req_valid;
  logic req_ready;
  logic [31:0] req_addr;
  logic [31:0] req_wdata;
  logic req_read;
  logic ret_valid;
  logic ret_ready;
  logic [31:0] ret_rdata;
  logic ret_err;
  logic cmd_valid;
  logic cmd_ready;
  logic [31:0] cmd_addr;
  logic [31:0] cmd_wdata;
  logic cmd_read;
  logic [1:0] cmd_size;
  logic rsp_valid;
  logic rsp_ready;
  logic [31:0] rsp_rdata;
  logic rsp_err;
  logic idle;

  clocking drv_cb @(negedge clk);
    default input #1step output #0;
    output req_valid, req_addr, req_wdata, req_read;
    input req_ready, ret_valid, ret_rdata, ret_err, idle;
  endclocking

  clocking mon_cb @(posedge clk);
    default input #1step;
    input rst_n, req_valid, req_ready, req_addr, req_wdata, req_read;
    input ret_valid, ret_ready, ret_rdata, ret_err;
    input cmd_valid, cmd_ready, cmd_addr, cmd_wdata, cmd_read, cmd_size;
    input rsp_valid, rsp_ready, rsp_rdata, rsp_err, idle;
  endclocking
endinterface

`include "uvm_macros.svh"
// 协议断言：只在复位释放后检查；失败直接触发 UVM error。
module kwt_icb_assertions(
  input logic clk, rst_n,
  input logic req_valid, req_ready, req_read,
  input logic [31:0] req_addr, req_wdata,
  input logic cmd_valid, cmd_ready, cmd_read,
  input logic [31:0] cmd_addr, cmd_wdata,
  input logic [1:0] cmd_size,
  input logic rsp_valid, rsp_ready,
  input logic ret_valid, ret_ready, ret_err,
  input logic [31:0] ret_rdata,
  input logic idle
);
  import uvm_pkg::*;
  property p_cmd_stable;
    @(posedge clk) disable iff (!rst_n)
    (cmd_valid && !cmd_ready) |=> (cmd_valid && $stable({cmd_read, cmd_addr, cmd_wdata, cmd_size}));
  endproperty
  property p_ret_stable;
    @(posedge clk) disable iff (!rst_n)
    (ret_valid && !ret_ready) |=> (ret_valid && $stable({ret_err, ret_rdata}));
  endproperty
  property p_cmd_shape;
    @(posedge clk) disable iff (!rst_n) cmd_valid |-> (cmd_size == 2'b10);
  endproperty
  property p_idle_quiet;
    @(posedge clk) disable iff (!rst_n) idle |-> (!cmd_valid && !ret_valid && req_ready);
  endproperty
  property p_reset_quiet;
    @(posedge clk) (!rst_n) |-> (!cmd_valid && !ret_valid);
  endproperty
  property p_one_command;
    @(posedge clk) disable iff (!rst_n) (cmd_valid && cmd_ready) |=> !cmd_valid;
  endproperty
  a_cmd_stable: assert property (p_cmd_stable) else `uvm_error("ASSERT", "ICB command changed while stalled")
  a_ret_stable: assert property (p_ret_stable) else `uvm_error("ASSERT", "ICB return changed while stalled")
  a_cmd_shape: assert property (p_cmd_shape) else `uvm_error("ASSERT", "ICB command size is not word")
  a_idle_quiet: assert property (p_idle_quiet) else `uvm_error("ASSERT", "ICB idle with active transaction")
  a_reset_quiet: assert property (p_reset_quiet) else `uvm_error("ASSERT", "ICB active during reset")
  a_one_command: assert property (p_one_command) else `uvm_error("ASSERT", "ICB issued two consecutive commands")
endmodule
