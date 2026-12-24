`timescale 1ns/1ps
// Icarus 可运行的加速器核心控制路径自检（组件级）：非法层号、基址/重叠配置错误、
// 复位后状态与错误任务不产生任何总线请求。不涉及数值计算，运行时间短。
module tb_kwt43_core_ctrl_selfcheck;
  localparam [31:0] BASE = 32'h10000000, BYTES = 32'h80000;
  localparam [31:0] XA = BASE + 32'h200, WA = BASE + 32'h4200, BA = BASE + 32'h14200, YA = BASE + 32'h18200;
  logic clk = 0;
  always #3.333333 clk = ~clk;
  logic rst_n = 0, task_valid = 0, task_ready, done_valid, done_ready = 0, busy;
  logic [31:0] task_x = XA, task_w = WA, task_b = BA, task_y = YA;
  logic [3:0] task_layer = 0;
  logic [11:0] task_scales = 12'h242;
  logic [31:0] status, sat_count, core_cycles;
  logic mem_valid, mem_ready = 1, mem_read;
  logic [31:0] mem_addr, mem_wdata;
  logic ret_valid = 0, ret_ready, ret_err = 0;
  logic [31:0] ret_rdata = 0;
  integer bus_requests = 0;

  kwt43_core #(.MEM_BASE(BASE), .MEM_BYTES(BYTES)) dut(
    .clk(clk), .rst_n(rst_n), .task_valid(task_valid), .task_ready(task_ready),
    .task_x(task_x), .task_w(task_w), .task_b(task_b), .task_y(task_y),
    .task_layer(task_layer), .task_scales(task_scales),
    .done_valid(done_valid), .done_ready(done_ready),
    .status(status), .sat_count(sat_count), .core_cycles(core_cycles), .busy(busy),
    .mem_valid(mem_valid), .mem_ready(mem_ready), .mem_addr(mem_addr), .mem_wdata(mem_wdata),
    .mem_read(mem_read), .ret_valid(ret_valid), .ret_ready(ret_ready),
    .ret_rdata(ret_rdata), .ret_err(ret_err)
  );
  always @(posedge clk) if (rst_n && mem_valid && mem_ready) bus_requests = bus_requests + 1;

  task automatic do_reset;
    begin
      @(negedge clk); rst_n = 0; task_valid = 0; done_ready = 0;
      repeat (4) @(negedge clk); rst_n = 1; @(negedge clk);
      if (!task_ready || done_valid || busy || mem_valid) $fatal(1, "CTRL_RESET_STATE");
    end
  endtask

  task automatic run_bad(input [3:0] layer, input [31:0] x, input [31:0] w, input [31:0] b, input [31:0] y,
                         input [31:0] exp_status, input integer exp_cycles);
    integer n;
    begin
      @(negedge clk); task_x = x; task_w = w; task_b = b; task_y = y; task_layer = layer; task_valid = 1;
      @(posedge clk); while (!task_ready) @(posedge clk);
      @(negedge clk); task_valid = 0;
      n = 0; while (!done_valid && n < 200) begin @(posedge clk); n = n + 1; end
      if (!done_valid) $fatal(1, "CTRL_TIMEOUT");
      if (status !== exp_status) $fatal(1, "CTRL_STATUS got=%0d expected=%0d", status, exp_status);
      if (core_cycles !== exp_cycles) $fatal(1, "CTRL_CYCLES got=%0d expected=%0d", core_cycles, exp_cycles);
      @(negedge clk); done_ready = 1; @(posedge clk); @(negedge clk); done_ready = 0;
      if (done_valid || busy || mem_valid) $fatal(1, "CTRL_DONE_NOT_RETIRED");
    end
  endtask

  initial begin
    do_reset();
    run_bad(4'd12, XA, WA, BA, YA, 32'd4, 1);
    $display("CTRL_ILLEGAL_LAYER_PASS status=4");
    run_bad(4'd0, XA + 2, WA, BA, YA, 32'd1, 1);
    $display("CTRL_MISALIGNED_X_PASS status=1");
    run_bad(4'd0, WA, WA, BA, YA, 32'd1, 1);
    $display("CTRL_OVERLAP_XW_PASS status=1");
    run_bad(4'd0, XA, WA, BA, BASE + BYTES - 32'h1000, 32'd1, 1);
    $display("CTRL_OUT_OF_RANGE_Y_PASS status=1");
    if (bus_requests != 0) $fatal(1, "CTRL_UNEXPECTED_BUS_TRAFFIC requests=%0d", bus_requests);
    $display("CORE_CTRL_SELFCHECK_PASS cases=4 bus_requests=%0d", bus_requests);
    $finish;
  end
  initial begin #1000000; $fatal(1, "CORE_CTRL_TIMEOUT"); end
endmodule
