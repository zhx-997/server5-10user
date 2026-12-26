// The shared memory is 32 banks of two 4096 x 16 single-port blocks.
// Keep the port widths, active-low write masks and synchronous read timing.
module RAMSP4096X16(
  output wire [15:0] Q, input wire CLK,CEN,GWEN,RET1N,
  input wire [11:0] A, input wire [15:0] D,WEN,
  input wire [2:0] EMA, input wire [1:0] EMAW
);
  RAMSP4096X16_beh ram(.*);
endmodule

// Check that the upstream boot procedure reaches the public E203's RAM.
// Observe the physical storage and the fetch interface without driving them.
module mgpr_boot_monitor;
  `define TB $root.complete_soc_tb
  `define CPU `TB.dut.soc.u_e203_subsys_main.u_e203_cpu_top
  `define MEM `CPU.u_e203_srams.u_e203_itcm_ram.u_e203_itcm_gnrl_ram.u_sirv_sim_ram
  initial begin
    wait(!`TB.boot_phase && `TB.rst_n);
    @(posedge `TB.reference_clk);
    for (integer n=0; n<`TB.boot_count; n++) begin
      if (`MEM.mem_r[n] !== `TB.boot_words[n])
        $fatal(1,"MGPR boot word %0d got=%h expected=%h", n, `MEM.mem_r[n], `TB.boot_words[n]);
    end
    $display("MGPR_BOOT_CHECK words=%0d", `TB.boot_count);
    $fflush;
  end
  integer elapsed=0;
  always @(negedge `TB.system_clk) if(`TB.system_reset_n && `TB.rst_n) begin
    elapsed++;
    if (elapsed<=15 || elapsed==100 || elapsed==1000) begin
      $display("MGPR_BOOT cycle=%0d rst=%b vec=%h pc=%h valid=%b ready=%b addr=%h data=%h",
        elapsed,`CPU.u_e203_cpu.rst_core,`CPU.pc_rtvec,`CPU.inspect_pc,
        `CPU.u_e203_cpu.ifu2itcm_icb_cmd_valid,`CPU.u_e203_cpu.ifu2itcm_icb_cmd_ready,
        `CPU.u_e203_cpu.ifu2itcm_icb_cmd_addr,`CPU.itcm_ram_dout);
      $fflush;
    end
    if (elapsed>20000 && `TB.task_request<0)
      $fatal(1,"No task request from MGPR firmware");
  end
  `undef MEM
  `undef CPU
  `undef TB
endmodule
bind complete_soc_tb mgpr_boot_monitor boot_monitor();
