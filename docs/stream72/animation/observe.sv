// Passive observer for a single task. Nothing is driven into the SoC.
`timescale 1ns/1fs
`define STB $root.stream_tb
`define BRG `STB.dut.u_e203_subsys_top.u_e203_subsys_main.u_stream
`define ENG `BRG.accel
`define DAT `ENG.datapath
`define LDR `ENG.loader
`define DOT0 `DAT.compute.column[0].mac.lane[0].dot
module stream72_observer;
  integer fd;
  string target;
  initial begin
    if (!$value$plusargs("EVENTS=%s", target)) $fatal(1,"missing EVENTS");
    fd = $fopen(target, "w");
    if (!fd) $fatal(1,"cannot open event trace");
    $fdisplay(fd,"cycle,event,a,b,c,d");
  end
  final $fclose(fd);

  task automatic sample(input string kind, input longint unsigned a,b,c,d);
    $fdisplay(fd,"%0d,%s,%0d,%0d,%0d,%0d",
              `STB.cycles-`STB.start_cycle+1,kind,a,b,c,d);
  endtask

  always @(posedge `STB.clk) if (`STB.measure) begin
    if (`BRG.launch) sample("launch",`BRG.c_addr,`BRG.c_data,`BRG.c_mask,`ENG.clean);
    if (`BRG.ctl_fire && `BRG.c_read) sample("poll",`ENG.active,`ENG.status,`BRG.c_addr,0);
    if (`BRG.local_reply && `BRG.c_accept) sample("reply",`BRG.c_rdata,`BRG.c_err,0,0);
    if (`ENG.start) sample("start",`ENG.command,0,0,0);
    if (`ENG.core_done) sample("done",`ENG.core_status,`ENG.used,`ENG.loaded,0);
    if (`BRG.g_valid && `BRG.g_ready && !`BRG.g_read)
      sample("cpu_gpio",`BRG.g_addr,`BRG.g_data,0,0);
    if (`STB.get) sample("gpio",`BRG.p_addr,`BRG.p_read,`BRG.p_data,`LDR.check_word);
    if (`LDR.state == 4 && `LDR.p_rsp && `LDR.check_word)
      sample("check",`LDR.checksum,`LDR.p_rdata,`LDR.inflight,`LDR.pending);
    if (`LDR.state == 7 && `LDR.drained) sample("release",`LDR.x_done,`LDR.panels,0,0);
    if (`BRG.active && `BRG.m_valid && `BRG.m_ready)
      sample("bridge",`BRG.m_addr,`BRG.m_read,`BRG.m_data,`BRG.m_mask);
    if (`BRG.active && `BRG.m_rsp && `BRG.m_accept)
      sample("retire",`BRG.m_rdata,`BRG.m_err,0,0);
    if (`STB.fire) sample("bus",`STB.ba,`STB.dut.sysmem_icb_cmd_read,`STB.bd,`STB.rsp);
    if (`STB.rsp) sample("response",`STB.dut.sysmem_icb_rsp_rdata,`STB.dut.sysmem_icb_rsp_err,0,0);
    if (`DAT.dma_start)
      sample("transfer",`DAT.write_job,`DAT.weights_job,`DAT.dma_group,`DAT.group_n);
    if (`DAT.dma_done) sample("transferred",`DAT.dma_write,`DAT.dma_error,0,0);
    if (`DAT.x_write) sample("x",`DAT.x_block,`DAT.value_k,`DAT.values,0);
    if (`DAT.w_write) sample("w",`DAT.reader.group_q,`DAT.value_k,`DAT.w_quad,`DAT.values);
    if (`DAT.b_write) sample("b",`DAT.reader.group_q,`DAT.bias_index,`DAT.bias_data,0);
    if (`DAT.compute.start) sample("compute",`DAT.group_n,`DAT.panels,0,0);
    if (`DAT.operand_read) sample("operand",`DAT.group_n,`DAT.compute.issue_row,`DAT.k,0);
    if (`DAT.compute.pair_valid && `DAT.group_n==0)
      sample("broadcast",`DAT.compute.block,`DAT.compute.weights[63:0],
             `DAT.compute.weights[127:64],`DAT.compute.last);
    if (`DOT0.product_valid && `DAT.group_n==0)
      sample("product",`DOT0.product[31:0],`DOT0.first,`DOT0.product_last,0);
    if (`DAT.result_commit)
      sample("result",`DAT.group_n,`DAT.row_m,`DAT.result_y[31:0],`DAT.mac_acc[39:0]);
  end
endmodule
bind stream_tb stream72_observer observe_stream72();
`undef DOT0
`undef LDR
`undef DAT
`undef ENG
`undef BRG
`undef STB
