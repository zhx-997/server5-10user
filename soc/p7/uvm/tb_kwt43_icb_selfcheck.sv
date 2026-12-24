`timescale 1ns/1ps
// Icarus Verilog 可运行的自检测试：对 p7 kwt43_icb_master 施加随机等待、
// 命令/返回反压、错误响应与两种复位恢复场景，逐拍比对参考模型。
module tb_kwt43_icb_selfcheck;
  logic clk = 0;
  always #3.333333 clk = ~clk;

  logic rst_n = 0;
  logic req_valid = 0, req_ready, req_read = 0;
  logic [31:0] req_addr = 0, req_wdata = 0;
  logic ret_valid, ret_ready = 0, ret_err;
  logic [31:0] ret_rdata;
  logic cmd_valid, cmd_ready, cmd_read, rsp_valid, rsp_ready, rsp_err, idle;
  logic [31:0] cmd_addr, cmd_wdata, rsp_rdata;
  logic [1:0] cmd_size;

  kwt43_icb_master dut(
    .clk(clk), .rst_n(rst_n), .req_valid(req_valid), .req_ready(req_ready),
    .req_addr(req_addr), .req_wdata(req_wdata), .req_read(req_read),
    .ret_valid(ret_valid), .ret_ready(ret_ready), .ret_rdata(ret_rdata), .ret_err(ret_err),
    .cmd_valid(cmd_valid), .cmd_ready(cmd_ready), .cmd_addr(cmd_addr), .cmd_wdata(cmd_wdata),
    .cmd_read(cmd_read), .cmd_size(cmd_size),
    .rsp_valid(rsp_valid), .rsp_ready(rsp_ready), .rsp_rdata(rsp_rdata), .rsp_err(rsp_err), .idle(idle)
  );

  // 从端随机行为：immediate 模式在命令同拍给响应，否则延迟 0..6 拍。
  logic immediate = 0;
  logic permit = 0;
  logic busy = 0;
  integer delay_count = 0;
  logic [31:0] bus_data = 0;
  logic bus_error = 0;
  wire command = cmd_valid && cmd_ready;
  wire response = rsp_valid && rsp_ready;
  assign cmd_ready = rst_n && permit && !busy;
  assign rsp_valid = rst_n && (immediate ? command : (busy && delay_count == 0));
  assign rsp_rdata = immediate ? (cmd_addr ^ cmd_wdata ^ 32'h95a371c2) : bus_data;
  assign rsp_err = immediate ? cmd_addr[4] : bus_error;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin busy <= 0; delay_count <= 0; end
    else if (!immediate) begin
      if (command) begin
        busy <= 1; delay_count <= 1 + (cmd_addr[7:2] % 7);
        bus_data <= cmd_addr ^ cmd_wdata ^ 32'h95a371c2;
        bus_error <= cmd_addr[4];
      end else if (busy && delay_count != 0) delay_count <= delay_count - 1;
      else if (response) busy <= 0;
    end
  end

  // 记分板
  logic [31:0] exp_addr, exp_wdata, exp_ret;
  logic exp_read, exp_err, pending = 0, sent = 0, stalled_cmd = 0, stalled_ret = 0;
  logic [64:0] saved_cmd;
  logic [32:0] saved_ret;
  integer accepted = 0, issued = 0, completed = 0, aborted = 0;
  integer cmd_stalls = 0, ret_stalls = 0, zero_rsp = 0, delayed_rsp = 0, errors = 0;

  always @(posedge clk) begin
    if (!rst_n) begin
      if (pending) aborted = aborted + 1;
      pending = 0; sent = 0; stalled_cmd = 0; stalled_ret = 0;
    end else begin
      if (stalled_cmd && (!cmd_valid || {cmd_read, cmd_addr, cmd_wdata} !== saved_cmd))
        $fatal(1, "ICB_CMD_CHANGED_WHILE_STALLED");
      if (stalled_ret && (!ret_valid || {ret_err, ret_rdata} !== saved_ret))
        $fatal(1, "ICB_RET_CHANGED_WHILE_STALLED");
      stalled_cmd = cmd_valid && !cmd_ready;
      stalled_ret = ret_valid && !ret_ready;
      saved_cmd = {cmd_read, cmd_addr, cmd_wdata};
      saved_ret = {ret_err, ret_rdata};
      if (stalled_cmd) cmd_stalls = cmd_stalls + 1;
      if (stalled_ret) ret_stalls = ret_stalls + 1;
      if (req_valid && req_ready) begin
        if (pending) $fatal(1, "ICB_SECOND_REQUEST");
        pending = 1; sent = 0; accepted = accepted + 1;
        exp_addr = req_addr; exp_wdata = req_wdata; exp_read = req_read;
        exp_ret = req_addr ^ req_wdata ^ 32'h95a371c2;
        exp_err = req_addr[4];
      end
      if (command) begin
        if (!pending || sent || cmd_addr !== exp_addr || cmd_wdata !== exp_wdata ||
            cmd_read !== exp_read || cmd_size !== 2'b10)
          $fatal(1, "ICB_COMMAND_MISMATCH addr=%h", cmd_addr);
        sent = 1; issued = issued + 1;
      end
      if (response) begin
        if (immediate) zero_rsp = zero_rsp + 1; else delayed_rsp = delayed_rsp + 1;
      end
      if (ret_valid && ret_ready) begin
        if (!pending || !sent || ret_rdata !== exp_ret || ret_err !== exp_err)
          $fatal(1, "ICB_RETURN_MISMATCH got=%h/%b exp=%h/%b", ret_rdata, ret_err, exp_ret, exp_err);
        pending = 0; completed = completed + 1;
        if (ret_err) errors = errors + 1;
      end
    end
  end

  integer seed = 20261224;
  task automatic transfer(input integer index);
    integer started;
    begin
      @(negedge clk);
      req_valid = 1; req_addr = 32'ha0000000 + 4 * index;
      req_wdata = $random(seed); req_read = index[0];
      started = 0;
      do @(posedge clk); while (!req_ready);
      @(negedge clk);
      req_valid = 0; req_addr = 32'hffffffff; req_wdata = 32'hdeadbeef; req_read = ~req_read;
      while (pending) begin
        permit = ($random(seed) & 7) != 0;
        ret_ready = ($random(seed) & 3) == 0;
        @(negedge clk);
        started = started + 1;
        if (started > 300) $fatal(1, "ICB_TRANSFER_TIMEOUT index=%0d", index);
      end
      ret_ready = 0;
    end
  endtask

  initial begin
    repeat (4) @(negedge clk);
    rst_n = 1;
    for (integer mode = 0; mode < 2; mode = mode + 1) begin
      immediate = (mode == 0);
      for (integer n = 0; n < 300; n = n + 1) transfer(n);
    end
    // 复位场景一：已接收但命令尚未发出时复位，释放后不得重放。
    @(negedge clk); permit = 0; ret_ready = 0; req_valid = 1;
    req_addr = 32'ha0010000; req_wdata = 7;
    @(posedge clk); @(negedge clk); req_valid = 0;
    repeat (3) @(negedge clk); rst_n = 0;
    repeat (3) @(negedge clk); rst_n = 1; permit = 1; ret_ready = 1;
    repeat (12) @(negedge clk);
    if (cmd_valid || ret_valid || !idle || busy) $fatal(1, "ICB_RESET_NOT_EMPTY");
    // 复位场景二：响应已返回但被反压时复位，释放后不得重放返回。
    immediate = 0; ret_ready = 0; permit = 1; req_valid = 1;
    req_addr = 32'ha0000020; req_wdata = 9;
    @(posedge clk); @(negedge clk); req_valid = 0;
    while (!ret_valid) @(negedge clk);
    rst_n = 0; repeat (3) @(negedge clk); rst_n = 1; ret_ready = 1;
    repeat (12) @(negedge clk);
    if (cmd_valid || ret_valid || !idle || busy) $fatal(1, "ICB_RESET_REPLAYED_RESPONSE");
    if (accepted != completed + aborted || completed != 600 || aborted != 2 ||
        zero_rsp != 300 || delayed_rsp != 301 || cmd_stalls < 10 || ret_stalls < 10 || errors == 0)
      $fatal(1, "ICB_COVERAGE_FAILED acc=%0d done=%0d abort=%0d zero=%0d delayed=%0d cs=%0d rs=%0d err=%0d",
             accepted, completed, aborted, zero_rsp, delayed_rsp, cmd_stalls, ret_stalls, errors);
    $display("ICB_SELFCHECK_PASS completed=%0d aborted=%0d immediate_rsp=%0d delayed_rsp=%0d cmd_stalls=%0d ret_stalls=%0d error_returns=%0d",
             completed, aborted, zero_rsp, delayed_rsp, cmd_stalls, ret_stalls, errors);
    $finish;
  end

  initial begin #5000000; $fatal(1, "ICB_SELFCHECK_TIMEOUT"); end
endmodule
