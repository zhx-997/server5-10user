// Gate replay oracles. Use the same sampling phase and time tags as fc1_sample.
bind kwt_nice_core fc1_sample #(.WIDTH(106),.NAME("kwt_nice_core_out")) gate_oracle (
  .pins({nice_active,nice_mem_holdup,nice_req_ready,nice_rsp_valid,nice_rsp_rdat,nice_rsp_err,nice_icb_cmd_valid,nice_icb_cmd_read,nice_icb_cmd_addr,nice_icb_cmd_wdata,nice_icb_cmd_size,nice_icb_rsp_ready}));

bind kwt_system_ingress fc1_sample #(.WIDTH(141),.NAME("kwt_system_ingress_out")) gate_oracle (
  .pins({host_ready,host_rsp,host_err,host_result,cpu_ready,cpu_rsp,cpu_err,cpu_result,bus_valid,bus_read,bus_take,bus_addr,bus_data,bus_mask}));

bind kwt_shared_sram fc1_sample #(.WIDTH(35),.NAME("kwt_shared_sram_out")) gate_oracle (
  .pins({cmd_ready,rsp_valid,rsp_err,rsp_rdata}));

// Capture bus requests already in progress at the timing boundary. Oldest
// first. No pre-trigger cycles are included in the reported counters.
module fc1_history #(parameter integer WIDTH=1, parameter string NAME="")(
  input wire [WIDTH-1:0] pins
);
  reg [WIDTH-1:0] history[0:127];
  integer fd;
  integer ptr=0;
  bit last=0;
  initial begin
    fd=$fopen({NAME,".samples"},"w");
    if (!fd) $fatal(1,"Cannot open pre-trigger trace");
  end
  always @(posedge tb_soc_boot.clk) begin
    if (tb_soc_boot.measuring && !last)
      for (integer j=0;j<128;j=j+1)
        $fdisplay(fd,"%0d %0d %h",tb_soc_boot.layer,j,history[(ptr+j)%128]);
    history[ptr]<=pins;
    ptr<=(ptr+1)%128;
    last<=tb_soc_boot.measuring;
  end
  final $fclose(fd);
endmodule

bind kwt_system_ingress fc1_history #(.WIDTH(178),.NAME("kwt_system_ingress_warm")) gate_history (
  .pins({rst_n,host_valid,host_read,host_take,host_addr,host_data,host_mask,
         cpu_valid,cpu_read,cpu_take,cpu_addr,cpu_data,cpu_mask,
         bus_ready,bus_rsp,bus_err,bus_result}));
bind kwt_shared_sram fc1_history #(.WIDTH(72),.NAME("kwt_shared_sram_warm")) gate_history (
  .pins({rst_n,cmd_valid,cmd_read,cmd_addr,cmd_wdata,cmd_wmask,rsp_ready}));
