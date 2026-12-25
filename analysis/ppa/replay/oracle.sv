// Gate replay oracles. Use the same sampling phase and time tags as fc1_sample.
bind kwt_nice_core fc1_sample #(.WIDTH(106),.NAME("kwt_nice_core_out")) gate_oracle (
  .pins({nice_active,nice_mem_holdup,nice_req_ready,nice_rsp_valid,nice_rsp_rdat,nice_rsp_err,nice_icb_cmd_valid,nice_icb_cmd_read,nice_icb_cmd_addr,nice_icb_cmd_wdata,nice_icb_cmd_size,nice_icb_rsp_ready}));

bind kwt_system_ingress fc1_sample #(.WIDTH(141),.NAME("kwt_system_ingress_out")) gate_oracle (
  .pins({host_ready,host_rsp,host_err,host_result,cpu_ready,cpu_rsp,cpu_err,cpu_result,bus_valid,bus_read,bus_take,bus_addr,bus_data,bus_mask}));

bind kwt_shared_sram fc1_sample #(.WIDTH(35),.NAME("kwt_shared_sram_out")) gate_oracle (
  .pins({cmd_ready,rsp_valid,rsp_err,rsp_rdata}));
