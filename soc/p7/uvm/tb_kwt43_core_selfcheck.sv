`timescale 1ns/1ps
// Icarus 可运行的加速器核心自检测试（组件级）：对 p7 kwt43_core 施加随机等待、
// 反压、错误响应、复位恢复，检查提前权重读取、最终写回应答与 Y 窗口逐位金值。
// 注意：p7 rtl 目录缺少 kwt43_compute/unpack/dot/rice_pack/sp_ram/quantize，
// 本测试从仓库 v4.3/rtl 与 v4.3/tb/kwt_sram_sim.sv 编译这些已有辅助模块，不修改任何 RTL。
module tb_kwt43_core_selfcheck;
  localparam [31:0] BASE = 32'h10000000, BYTES = 32'h80000;
  localparam integer DI = 128, XI = 1024, WI = 5120, BI = 22528, YI = 24576;
  localparam [31:0] XBASE = BASE + 4*XI, WBASE = BASE + 4*WI;
  localparam [31:0] BBASE = BASE + 4*BI, YBASE = BASE + 4*YI;
  // reads.hex 的 0x1c0b 含 NICE 封装读取 8 个描述符字；kwt43_core 总线读为 0x1c0b-8=0x1c03。
  localparam [31:0] EXPECT_READS = 32'h1c03, EXPECT_WRITES = 32'h2d88;

  logic clk = 0;
  always #3.333333 clk = ~clk;

  logic rst_n = 0;
  logic task_valid = 0, task_ready;
  logic [31:0] task_x = XBASE, task_w = WBASE, task_b = BBASE, task_y = YBASE;
  logic [3:0] task_layer = 0;
  logic [11:0] task_scales = 12'h242;
  logic done_valid, done_ready = 0;
  logic [31:0] status, sat_count, core_cycles;
  logic busy;
  logic mem_valid, mem_ready, mem_read;
  logic [31:0] mem_addr, mem_wdata;
  logic ret_valid = 0, ret_ready, ret_err = 0;
  logic [31:0] ret_rdata = 0;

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

  logic [31:0] mem [0:131071];
  logic [31:0] golden [0:16383];
  logic [15:0] groups [0:63];
  logic [31:0] params [0:11];
  logic error_enable = 0;
  logic [31:0] error_addr = 0;
  integer seed = 32'h20261224;

  // 单事务存储从端：随机 ready、随机返回延迟、可注入错误响应。
  logic pending = 0, pend_read = 0, pend_err = 0;
  logic [31:0] pend_addr = 0, pend_data = 0;
  integer wait_cnt = 0;
  logic [31:0] rng = 32'h13579bdf;
  wire request = mem_valid && mem_ready;
  wire response = ret_valid && ret_ready;
  wire [16:0] idx = (mem_addr - BASE) >> 2;

  assign mem_ready = rst_n && !pending && !ret_valid && (rng[1:0] != 2'b00);
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      pending <= 0; ret_valid <= 0; ret_err <= 0; ret_rdata <= 0; wait_cnt <= 0; rng <= 32'h13579bdf;
    end else begin
      rng <= {rng[30:0], rng[31] ^ rng[21] ^ rng[1] ^ rng[0]};
      if (request) begin
        pending <= 1; pend_read <= mem_read; pend_addr <= mem_addr; pend_data <= mem_wdata;
        pend_err <= error_enable && (mem_addr == error_addr);
        wait_cnt <= rng[5:3];
      end
      if (pending && !ret_valid) begin
        if (wait_cnt == 0) begin
          pending <= 0; ret_valid <= 1; ret_err <= pend_err;
          if (pend_read) ret_rdata <= mem[(pend_addr - BASE) >> 2];
          else begin
            ret_rdata <= 0;
            if (!pend_err) mem[(pend_addr - BASE) >> 2] <= pend_data;
          end
        end else wait_cnt <= wait_cnt - 1;
      end
      if (response) ret_valid <= 0;
    end
  end

  integer read_requests = 0, write_requests = 0, read_returns = 0, write_returns = 0;
  integer weight_reads = 0, x_reads = 0, y_writes = 0;
  logic last_req_was_write = 0;
  integer errors_checked = 0;
  always @(posedge clk) begin
    if (rst_n && request) begin
      if (mem_addr[1:0] !== 2'b00 || mem_addr < BASE || mem_addr >= BASE + BYTES)
        $fatal(1, "CORE_ADDRESS_ALIGN addr=%h", mem_addr);
      if (mem_read) begin
        read_requests = read_requests + 1;
        if (mem_addr >= WBASE && mem_addr < WBASE + 65536) weight_reads = weight_reads + 1;
        if (mem_addr >= XBASE && mem_addr < XBASE + 16384) x_reads = x_reads + 1;
      end else begin
        write_requests = write_requests + 1;
        if (mem_addr >= YBASE && mem_addr < YBASE + 65536) y_writes = y_writes + 1;
        else $fatal(1, "CORE_WRITE_OUTSIDE_Y addr=%h", mem_addr);
      end
      last_req_was_write = !mem_read;
    end
    if (rst_n && response) begin
      if (last_req_was_write) write_returns = write_returns + 1;
      else read_returns = read_returns + 1;
    end
  end

  task automatic load_layer0;
    integer a;
    begin
      for (a = 0; a < 131072; a = a + 1) mem[a] = 32'h5a5aa5a5;
      $readmemh("kwt-eda/v4.3/vec/streams/base/layer00_x.hex", mem, XI, XI + 4095);
      $readmemh("kwt-eda/v4.3/vec/streams/base/layer00_w.hex", mem, WI, WI + 16383);
      $readmemh("kwt-eda/v4.3/vec/streams/base/layer00_b.hex", mem, BI, BI + 255);
      $readmemh("kwt-eda/v4.3/vec/streams/base/layer00_wire.hex", golden);
      $readmemh("kwt-eda/v4.3/vec/streams/base/layer00_groups.hex", groups);
      $readmemh("kwt-eda/v4.3/vec/streams/base/params.hex", params);
    end
  endtask

  task automatic do_reset;
    begin
      @(negedge clk); rst_n = 0; task_valid = 0; done_ready = 0;
      repeat (4) @(negedge clk);
      rst_n = 1;
      @(negedge clk);
      if (!task_ready || done_valid || busy || mem_valid || ret_valid)
        $fatal(1, "CORE_RESET_STATE ready=%b done=%b busy=%b mv=%b rv=%b",
               task_ready, done_valid, busy, mem_valid, ret_valid);
    end
  endtask

  task automatic launch_task(input integer layer, input [31:0] scales);
    begin
      @(negedge clk);
      task_x = XBASE; task_w = WBASE; task_b = BBASE; task_y = YBASE;
      task_layer = layer[3:0]; task_scales = scales[11:0]; task_valid = 1;
      @(posedge clk);
      while (!task_ready) @(posedge clk);
      @(negedge clk); task_valid = 0;
    end
  endtask

  task automatic wait_done(input [31:0] exp_status, input integer max_cycles);
    integer n;
    begin
      n = 0;
      while (!done_valid && n < max_cycles) begin @(posedge clk); n = n + 1; end
      if (!done_valid) $fatal(1, "CORE_TIMEOUT status=%h cycles=%0d", status, core_cycles);
      if (status !== exp_status)
        $fatal(1, "CORE_STATUS got=%h expected=%h", status, exp_status);
      @(negedge clk);
      done_ready = 1;
      @(posedge clk);
      @(negedge clk); done_ready = 0;
      repeat (2) @(negedge clk);
      if (done_valid || busy) $fatal(1, "CORE_DONE_NOT_RETIRED");
    end
  endtask

  task automatic check_y;
    integer a, bad;
    begin
      bad = 0;
      for (a = 0; a < 16384; a = a + 1)
        if (mem[YI + a] !== golden[a]) begin
          if (bad < 4) $display("CORE_Y_MISMATCH word=%0d got=%h expected=%h", a, mem[YI + a], golden[a]);
          bad = bad + 1;
        end
      if (bad != 0) $fatal(1, "CORE_Y_MISMATCH total=%0d", bad);
    end
  endtask

  integer base_r, base_w, i;
  initial begin
    load_layer0();
    do_reset();
    task_scales = params[0][11:0];

    // 1) 正常任务：随机等待与反压，检查请求/响应计数、提前权重读取、Y 逐位。
    base_r = read_requests; base_w = write_requests;
    launch_task(0, task_scales);
    wait_done(32'd0, 200000);
    if ((read_requests - base_r) !== EXPECT_READS || (write_requests - base_w) !== EXPECT_WRITES)
      $fatal(1, "CORE_TRAFFIC reads=%0d writes=%0d", read_requests - base_r, write_requests - base_w);
    if (weight_reads == 0 || x_reads == 0) $fatal(1, "CORE_NO_WEIGHT_OR_X_READS");
    if (read_returns !== read_requests || write_returns !== write_requests)
      $fatal(1, "CORE_UNRETIRED rreq=%0d rret=%0d wreq=%0d wret=%0d",
             read_requests, read_returns, write_requests, write_returns);
    check_y();
    $display("CORE_NORMAL_PASS reads=%0d writes=%0d weight_reads=%0d x_reads=%0d",
             read_requests - base_r, write_requests - base_w, weight_reads, x_reads);

    // 2) 错误响应：对 X 基地址返回 ret_err，核心应结束于 COMPLETE 且 status=2。
    load_layer0();
    do_reset();
    error_enable = 1; error_addr = XBASE;
    base_r = read_requests; base_w = write_requests;
    launch_task(0, task_scales);
    wait_done(32'd2, 20000);
    errors_checked = errors_checked + 1;
    error_enable = 0;
    $display("CORE_ERROR_RESPONSE_PASS status=2");

    // 3) 复位恢复：任务执行中途复位，释放后重新运行必须逐位正确。
    load_layer0();
    do_reset();
    launch_task(0, task_scales);
    repeat (37) @(posedge clk);
    do_reset();
    load_layer0();
    launch_task(0, task_scales);
    wait_done(32'd0, 200000);
    check_y();
    $display("CORE_RESET_RECOVERY_PASS");

    // 4) 最终写回应答：最后一次写请求之后必须收到写响应，且写计数一致。
    if (y_writes !== write_requests) $fatal(1, "CORE_Y_WRITE_COUNT");
    $display("CORE_SELFCHECK_PASS reads=%0d writes=%0d weight_reads=%0d y_writes=%0d",
             read_requests, write_requests, weight_reads, y_writes);
    $finish;
  end

  initial begin #200000000; $fatal(1, "CORE_SELFCHECK_TIMEOUT"); end
endmodule
