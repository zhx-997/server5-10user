// Boundary samples at rising edges. Capture through the end of measurement.
// The converter trims each layer at its last acknowledged NICE write.
module fc1_sample #(parameter integer WIDTH=1, parameter string NAME="")(
  input wire [WIDTH-1:0] pins
);
  integer fd;
  initial begin
    fd=$fopen({NAME,".samples"},"w");
    if (!fd) $fatal(1,"Cannot open trace");
  end
  always @(posedge tb_soc_boot.clk)
    if (tb_soc_boot.measuring)
      $fdisplay(fd,"%0d %0d %h",tb_soc_boot.layer,
                tb_soc_boot.cycles-tb_soc_boot.start_cycle,pins);
  final $fclose(fd);
endmodule

bind kwt_nice_core fc1_sample #(.WIDTH(134),.NAME("kwt_nice_core")) pin_trace (
  .pins({nice_rst_n,nice_req_valid,nice_req_inst,nice_req_rs1,nice_req_rs2,
         nice_rsp_ready,nice_icb_cmd_ready,nice_icb_rsp_valid,
         nice_icb_rsp_rdata,nice_icb_rsp_err}));
bind kwt_system_ingress fc1_sample #(.WIDTH(178),.NAME("kwt_system_ingress")) pin_trace (
  .pins({rst_n,host_valid,host_read,host_take,host_addr,host_data,host_mask,
         cpu_valid,cpu_read,cpu_take,cpu_addr,cpu_data,cpu_mask,
         bus_ready,bus_rsp,bus_err,bus_result}));
bind kwt_shared_sram fc1_sample #(.WIDTH(72),.NAME("kwt_shared_sram")) pin_trace (
  .pins({rst_n,cmd_valid,cmd_read,cmd_addr,cmd_wdata,cmd_wmask,rsp_ready}));
