// SPDX-License-Identifier: MIT
// Observe only accepted transactions at the actual decoded SRAM port.
bit measuring=0;
bit [131071:0] fresh;
integer output_count, progress_count, weight_after_start, host_words;
integer total_host=0, total_overlap=0;
localparam [31:0] Y_START=32'ha0018000, Y_END=32'ha0024600;
wire [31:0] physical=dut.sysmem_icb_cmd_addr;
wire [16:0] idx=physical[18:2];
wire [31:0] payload=dut.sysmem_icb_cmd_wdata;
task automatic begin_measurement;
  fresh='0; output_count=0; progress_count=0;
  weight_after_start=0; host_words=0; measuring=1;
endtask
always @(posedge clk) if(measuring) begin
  if(load_valid && load_ready && !load_read) host_words=host_words+1;
  if(dut.sysmem_icb_cmd_valid && dut.sysmem_icb_cmd_ready) begin
    if(physical[31:19]!==13'h1400 || physical[1:0]!==0) $fatal(1,"Address %h",physical);
    if(dut.sysmem_icb_cmd_read) begin
      if(physical>=32'ha0000200 && !fresh[idx]) $fatal(1,"Stale read %h",physical);
    end else begin
      if(dut.sysmem_icb_cmd_wmask!==4'hf) $fatal(1,"Partial write");
      if(physical==32'ha0000040) begin
        if(payload!==(32'h4b74b400+progress_count)) $fatal(1,"Progress order");
        progress_count=progress_count+1;
      end
      if(physical>=32'ha0005000 && physical<32'ha0015000 && nice_requests>begin_requests)
        weight_after_start=weight_after_start+1;
      if(physical>=Y_START) begin
        if(physical>=Y_END || fresh[idx]) $fatal(1,"Invalid Y write %h",physical);
        if(payload!==expected[(physical-Y_START)>>2]) $fatal(1,"Bad Y at %h",physical);
        output_count=output_count+1;
      end
      fresh[idx]=1;
    end
  end
end
task automatic finish_measurement;
  measuring=0;
  if(progress_count!=17 || output_count!=12672 || nice_writes!=12672 || weight_after_start==0)
    $fatal(1,"Coverage markers=%0d writes=%0d NICE=%0d overlap=%0d",progress_count,output_count,nice_writes,weight_after_start);
  total_host=total_host+host_words;
  total_overlap=total_overlap+weight_after_start;
  $display("P8_TRAFFIC cumulative_load=%0d cumulative_overlapped_weights=%0d",total_host,total_overlap);
endtask

// Keep the first instruction download visible on boot failures.
always @(posedge clk) if(rst_n && itcm_responses==0 && (iv || irv || ia==0)) begin
  $display("BOOT_BUS cycle=%0d iv=%b ready=%b response=%b active=%b gate=%b ram_cs=%b pc=%h",
    cycles,iv,ir,irv,`CPU.itcm_active,`CPU.u_e203_clk_ctrl.itcm_clk_en,
    `CPU.u_e203_itcm_ctrl.u_sram_icb_ctrl.ram_cs,pc);
end
always @(posedge clk) if(rst_n && itcm_responses==0 && iv)
  $display("ITCM_FIFO queue_ready=%b",`CPU.u_e203_itcm_ctrl.u_sram_icb_ctrl.u_native_ctrl.queue_ready);
