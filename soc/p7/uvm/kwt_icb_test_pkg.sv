// KWT-1 ICB 主机 UVM 随机序列、虚拟序列与测试。
package kwt_icb_test_pkg;
  import uvm_pkg::*;
  `include "uvm_macros.svh"
  import kwt_icb_uvm_pkg::*;

  class kwt_icb_rand_seq extends uvm_sequence #(kwt_icb_item);
    int unsigned count = 200;
    `uvm_object_utils(kwt_icb_rand_seq)
    function new(string name = "kwt_icb_rand_seq");
      super.new(name);
    endfunction
    task body();
      kwt_icb_item tr;
      repeat (count) begin
        tr = kwt_icb_item::type_id::create("tr");
        start_item(tr);
        if (!tr.randomize())
          `uvm_fatal("SEQ", "kwt_icb_item randomization failed")
        finish_item(tr);
      end
    endtask
  endclass

  // ICB 协议组件测试：kwt43_icb_master 单事务主机，随机等待、反压、错误响应与逐位比对。
  class kwt_icb_test extends uvm_test;
    kwt_icb_env env;
    `uvm_component_utils(kwt_icb_test)
    function new(string name, uvm_component parent);
      super.new(name, parent);
    endfunction
    function void build_phase(uvm_phase phase);
      super.build_phase(phase);
      env = kwt_icb_env::type_id::create("env", this);
    endfunction
    task run_phase(uvm_phase phase);
      kwt_icb_rand_seq seq;
      phase.raise_objection(this);
      seq = kwt_icb_rand_seq::type_id::create("seq");
      seq.count = 200;
      seq.start(env.agent.sqr);
      // 序列在最后一笔请求握手后结束，等待该笔返回退休及 DUT 回到空闲。
      wait (env.agent.sb.pending == 0 && env.agent.mon.vif.idle === 1'b1);
      repeat (3) @(env.agent.mon.vif.mon_cb);
      phase.drop_objection(this);
    endtask
  endclass
endpackage
