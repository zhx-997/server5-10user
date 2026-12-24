// KWT-1 ICB 主机验证的 UVM 事务、观察器和记分板。
package kwt_icb_uvm_pkg;
  import uvm_pkg::*;
  `include "uvm_macros.svh"

  class kwt_icb_item extends uvm_sequence_item;
    rand bit [31:0] addr;
    rand bit [31:0] wdata;
    rand bit        read;
    rand bit        inject_reset;
    rand int unsigned reset_after;
    bit             response_error;
    bit             completed;
    bit [31:0]      response_data;
    constraint c_default {
      addr[1:0] == 2'b00;
      reset_after inside {[0:6]};
      inject_reset dist {0 := 98, 1 := 2};
    }
    `uvm_object_utils_begin(kwt_icb_item)
      `uvm_field_int(addr, UVM_ALL_ON)
      `uvm_field_int(wdata, UVM_ALL_ON)
      `uvm_field_int(read, UVM_ALL_ON)
      `uvm_field_int(inject_reset, UVM_ALL_ON)
      `uvm_field_int(reset_after, UVM_ALL_ON)
    `uvm_object_utils_end
    function new(string name = "kwt_icb_item");
      super.new(name);
    endfunction
  endclass

  // 每个时钟周期采样的握手快照；scoreboard 用它逐拍检查协议。
  class kwt_icb_cycle extends uvm_object;
    bit        rst_n;
    bit        req_valid, req_ready, req_read;
    bit [31:0] req_addr, req_wdata;
    bit        ret_valid, ret_ready, ret_err;
    bit [31:0] ret_rdata;
    bit        cmd_valid, cmd_ready, cmd_read;
    bit [31:0] cmd_addr, cmd_wdata;
    bit [1:0]  cmd_size;
    bit        rsp_valid, rsp_ready, rsp_err;
    bit [31:0] rsp_rdata;
    bit        idle;
    `uvm_object_utils(kwt_icb_cycle)
    function new(string name = "kwt_icb_cycle");
      super.new(name);
    endfunction
  endclass

  class kwt_icb_monitor extends uvm_monitor;
    virtual kwt_icb_if vif;
    uvm_analysis_port #(kwt_icb_cycle) ap;
    int unsigned sampled_cycles;
    `uvm_component_utils(kwt_icb_monitor)
    function new(string name, uvm_component parent);
      super.new(name, parent);
      ap = new("ap", this);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(virtual kwt_icb_if)::get(this, "", "vif", vif))
        `uvm_fatal("MON", "virtual kwt_icb_if not configured")
    endfunction
    task run_phase(uvm_phase phase);
      kwt_icb_cycle c;
      forever begin
        @(vif.mon_cb);
        c = kwt_icb_cycle::type_id::create("cycle");
        c.rst_n = vif.mon_cb.rst_n;
        c.req_valid = vif.mon_cb.req_valid; c.req_ready = vif.mon_cb.req_ready;
        c.req_read = vif.mon_cb.req_read; c.req_addr = vif.mon_cb.req_addr;
        c.req_wdata = vif.mon_cb.req_wdata;
        c.ret_valid = vif.mon_cb.ret_valid; c.ret_ready = vif.mon_cb.ret_ready;
        c.ret_err = vif.mon_cb.ret_err; c.ret_rdata = vif.mon_cb.ret_rdata;
        c.cmd_valid = vif.mon_cb.cmd_valid; c.cmd_ready = vif.mon_cb.cmd_ready;
        c.cmd_read = vif.mon_cb.cmd_read; c.cmd_addr = vif.mon_cb.cmd_addr;
        c.cmd_wdata = vif.mon_cb.cmd_wdata; c.cmd_size = vif.mon_cb.cmd_size;
        c.rsp_valid = vif.mon_cb.rsp_valid; c.rsp_ready = vif.mon_cb.rsp_ready;
        c.rsp_err = vif.mon_cb.rsp_err; c.rsp_rdata = vif.mon_cb.rsp_rdata;
        c.idle = vif.mon_cb.idle;
        sampled_cycles++;
        ap.write(c);
      end
    endtask
  endclass

  // 参考模型与 DUT 的握手逐拍对齐；所有期望值由请求与响应驱动产生，不引用 DUT 内部信号。
  class kwt_icb_scoreboard extends uvm_scoreboard;
    uvm_analysis_imp #(kwt_icb_cycle, kwt_icb_scoreboard) imp;
    bit        pending;
    bit        command_sent;
    bit [31:0] exp_addr, exp_wdata;
    bit        exp_read;
    bit        rsp_seen;
    bit        exp_rsp_err;
    bit [31:0] exp_rsp_data;
    bit        held_cmd;
    bit [31:0] held_addr, held_wdata;
    bit        held_read;
    bit [1:0]  held_size;
    bit        held_ret;
    bit [31:0] held_rdata;
    bit        held_err;
    int unsigned accepted, issued, responses, returned, aborted;
    int unsigned cmd_stalls, ret_stalls;
    `uvm_component_utils(kwt_icb_scoreboard)
    function new(string name, uvm_component parent);
      super.new(name, parent);
      imp = new("imp", this);
    endfunction
    function void write(kwt_icb_cycle c);
      if (!c.rst_n) begin
        if (pending) aborted++;
        pending = 0; command_sent = 0; rsp_seen = 0;
        held_cmd = 0; held_ret = 0;
        return;
      end
      // 反压期间命令和返回载荷必须保持不变。
      if (held_cmd && (!c.cmd_valid || {c.cmd_read, c.cmd_addr, c.cmd_wdata, c.cmd_size} !==
                       {held_read, held_addr, held_wdata, held_size}))
        `uvm_error("SB", "ICB command changed during cmd_ready stall")
      if (held_ret && (!c.ret_valid || {c.ret_err, c.ret_rdata} !== {held_err, held_rdata}))
        `uvm_error("SB", "ICB return changed during ret_ready stall")
      held_cmd = c.cmd_valid && !c.cmd_ready;
      held_ret = c.ret_valid && !c.ret_ready;
      {held_read, held_addr, held_wdata, held_size} = {c.cmd_read, c.cmd_addr, c.cmd_wdata, c.cmd_size};
      {held_err, held_rdata} = {c.ret_err, c.ret_rdata};
      if (held_cmd) cmd_stalls++;
      if (held_ret) ret_stalls++;
      // idle 与当拍握手属于同一采样时刻，先在更新 pending 前检查其静默约束。
      if (c.idle && (pending || c.cmd_valid || c.ret_valid))
        `uvm_error("SB", "idle asserted with pending transaction")

      // 先处理返回退休，再处理同拍可接收的新请求（DUT 允许成功返回与新请求同拍）。
      if (c.ret_valid && c.ret_ready) begin
        if (!pending || !command_sent || !rsp_seen) `uvm_error("SB", "ICB return without completed command/response")
        if (c.ret_err !== exp_rsp_err || c.ret_rdata !== exp_rsp_data)
          `uvm_error("SB", $sformatf("ICB return mismatch got err=%b data=%h expected err=%b data=%h",
                                     c.ret_err, c.ret_rdata, exp_rsp_err, exp_rsp_data))
        pending = 0; returned++;
      end
      if (c.req_valid && c.req_ready) begin
        if (pending) `uvm_error("SB", "second request accepted while first is pending")
        pending = 1; command_sent = 0; rsp_seen = 0;
        exp_addr = c.req_addr; exp_wdata = c.req_wdata; exp_read = c.req_read;
        accepted++;
      end
      if (c.cmd_valid && c.cmd_ready) begin
        if (!pending || command_sent) `uvm_error("SB", "unexpected ICB command")
        if (c.cmd_addr !== exp_addr || c.cmd_wdata !== exp_wdata || c.cmd_read !== exp_read || c.cmd_size !== 2'b10)
          `uvm_error("SB", $sformatf("ICB command mismatch got addr=%h data=%h read=%b size=%b",
                                     c.cmd_addr, c.cmd_wdata, c.cmd_read, c.cmd_size))
        command_sent = 1; issued++;
      end
      if (c.rsp_valid && c.rsp_ready) begin
        if (rsp_seen) `uvm_error("SB", "duplicate ICB response handshake")
        rsp_seen = 1; exp_rsp_err = c.rsp_err; exp_rsp_data = c.rsp_rdata;
        responses++;
      end
    endfunction
    function void report_phase(uvm_phase phase);
      super.report_phase(phase);
      `uvm_info("SB", $sformatf("ICB summary accepted=%0d issued=%0d responses=%0d returned=%0d aborted=%0d cmd_stalls=%0d ret_stalls=%0d",
                                accepted, issued, responses, returned, aborted, cmd_stalls, ret_stalls), UVM_LOW)
      if (accepted != returned + aborted)
        `uvm_error("SB", "accepted transactions not all retired or aborted by reset")
      if (returned == 0)
        `uvm_error("SB", "no transaction returned")
    endfunction
  endclass

  class kwt_icb_sequencer extends uvm_sequencer #(kwt_icb_item);
    `uvm_component_utils(kwt_icb_sequencer)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
  endclass

  class kwt_icb_driver extends uvm_driver #(kwt_icb_item);
    virtual kwt_icb_if vif;
    `uvm_component_utils(kwt_icb_driver)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      if (!uvm_config_db#(virtual kwt_icb_if)::get(this, "", "vif", vif))
        `uvm_fatal("DRV", "virtual kwt_icb_if not configured")
    endfunction
    task run_phase(uvm_phase phase);
      kwt_icb_item tr;
      // 复位由顶层 initial 释放；driver 只在事务注入复位时驱动 rst_n。
      forever begin
        seq_item_port.get_next_item(tr);
        drive_one(tr);
        seq_item_port.item_done();
      end
    endtask
    task drive_one(kwt_icb_item tr);
      @(vif.drv_cb);
      vif.drv_cb.req_valid <= 1; vif.drv_cb.req_addr <= tr.addr;
      vif.drv_cb.req_wdata <= tr.wdata; vif.drv_cb.req_read <= tr.read;
      // 在上升沿采样握手；valid 保持到同一握手被接收，随后在下降沿撤销。
      do @(vif.mon_cb); while (!(vif.mon_cb.req_valid && vif.mon_cb.req_ready));
      @(vif.drv_cb);
      vif.drv_cb.req_valid <= 0; vif.drv_cb.req_addr <= 32'hdeadbeef;
      vif.drv_cb.req_wdata <= 32'hdeadbeef; vif.drv_cb.req_read <= ~tr.read;
      if (tr.inject_reset) begin
        // 事务已接收后在任意阶段拉低复位，释放后检查不得重放。
        repeat (tr.reset_after) @(vif.drv_cb);
        vif.rst_n <= 0;
        repeat (3) @(vif.drv_cb);
        vif.rst_n <= 1;
        repeat (2) @(vif.drv_cb);
      end
    endtask
  endclass

  class kwt_icb_coverage extends uvm_subscriber #(kwt_icb_cycle);
    `uvm_component_utils(kwt_icb_coverage)
    bit c_read, c_err, c_cmd_stall, c_ret_stall, c_reset, c_idle;
    covergroup cg_icb;
      cp_read: coverpoint c_read { bins read = {1}; bins write = {0}; }
      cp_err: coverpoint c_err { bins ok = {0}; bins error = {1}; }
      cp_cmd_stall: coverpoint c_cmd_stall { bins no_stall = {0}; bins stall = {1}; }
      cp_ret_stall: coverpoint c_ret_stall { bins no_stall = {0}; bins stall = {1}; }
      cp_reset: coverpoint c_reset { bins active = {0}; bins in_reset = {1}; }
      cp_idle: coverpoint c_idle { bins idle = {1}; bins busy = {0}; }
      cx_read_err: cross cp_read, cp_err;
      cx_cmd_ret: cross cp_cmd_stall, cp_ret_stall;
    endgroup
    function new(string name, uvm_component parent);
      super.new(name, parent);
      cg_icb = new();
    endfunction
    function void write(kwt_icb_cycle t);
      c_read = t.req_read; c_err = t.ret_err;
      c_cmd_stall = t.cmd_valid && !t.cmd_ready;
      c_ret_stall = t.ret_valid && !t.ret_ready;
      c_reset = !t.rst_n; c_idle = t.idle;
      cg_icb.sample();
    endfunction
    function void report_phase(uvm_phase phase);
      super.report_phase(phase);
      `uvm_info("COV", $sformatf("ICB functional coverage=%0.2f%%", cg_icb.get_inst_coverage()), UVM_LOW)
    endfunction
  endclass

  class kwt_icb_agent extends uvm_agent;
    kwt_icb_driver drv; kwt_icb_monitor mon; kwt_icb_sequencer sqr; kwt_icb_scoreboard sb; kwt_icb_coverage cov;
    `uvm_component_utils(kwt_icb_agent)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      mon = kwt_icb_monitor::type_id::create("mon", this);
      sb  = kwt_icb_scoreboard::type_id::create("sb", this);
      cov = kwt_icb_coverage::type_id::create("cov", this);
      drv = kwt_icb_driver::type_id::create("drv", this);
      sqr = kwt_icb_sequencer::type_id::create("sqr", this);
    endfunction
    function void connect_phase(uvm_phase phase);
      drv.seq_item_port.connect(sqr.seq_item_export);
      mon.ap.connect(sb.imp);
      mon.ap.connect(cov.analysis_export);
    endfunction
  endclass

  class kwt_icb_env extends uvm_env;
    kwt_icb_agent agent;
    `uvm_component_utils(kwt_icb_env)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      agent = kwt_icb_agent::type_id::create("agent", this);
    endfunction
  endclass
endpackage
