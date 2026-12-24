// SPDX-License-Identifier: MIT
// Two ICB requesters upstream of e203_subsys_mems. One response owner.
// Keep a stalled grant stable and alternate on contention.
module kwt_system_ingress (
  input wire clk, rst_n,
  input wire host_valid, host_read, host_take,
  input wire [31:0] host_addr, host_data,
  input wire [3:0] host_mask,
  output wire host_ready, host_rsp, host_err,
  output wire [31:0] host_result,
  input wire cpu_valid, cpu_read, cpu_take,
  input wire [31:0] cpu_addr, cpu_data,
  input wire [3:0] cpu_mask,
  output wire cpu_ready, cpu_rsp, cpu_err,
  output wire [31:0] cpu_result,
  output wire bus_valid, bus_read, bus_take,
  output wire [31:0] bus_addr, bus_data,
  output wire [3:0] bus_mask,
  input wire bus_ready, bus_rsp, bus_err,
  input wire [31:0] bus_result
);
  reg busy, owner, locked, held;
  wire blocked;
  wire eligible=cpu_valid && !blocked;
  wire host=locked ? held : host_valid && (!eligible || !owner);
  assign bus_take=rst_n && busy && (owner ? host_take : cpu_take);
  wire retire=bus_take && bus_rsp;
  wire available=rst_n && (!busy || retire);
  assign bus_valid=available && (host ? host_valid : eligible);
  assign bus_addr=host ? host_addr : cpu_addr;
  assign bus_data=host ? host_data : cpu_data;
  assign bus_mask=host ? host_mask : cpu_mask;
  assign bus_read=host ? host_read : cpu_read;
  assign host_ready=available && host && bus_ready;
  assign cpu_ready=available && !host && !blocked && bus_ready;
  assign host_rsp=rst_n && busy && owner && bus_rsp;
  assign cpu_rsp=rst_n && busy && !owner && bus_rsp;
  assign host_err=host_rsp && bus_err;
  assign cpu_err=cpu_rsp && bus_err;
  assign host_result=bus_result;
  assign cpu_result=bus_result;
  wire issue=bus_valid && bus_ready;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin busy<=0; owner<=0; locked<=0; held<=0; end
    else begin
      busy<=issue || (busy && !retire);
      if(issue) owner<=host;
      locked<=bus_valid && !bus_ready;
      if(bus_valid && !bus_ready) held<=host;
    end
  end
  kwt_panel_release progress(
    .clk(clk),.rst_n(rst_n),.load_fire(issue && host),.load_read(host_read),
    .load_addr(host_addr),.load_data(host_data),.load_mask(host_mask),
    .ack(retire && owner),.err(bus_err),
    .read_request(cpu_read),.address(cpu_addr),.blocked(blocked)
  );
endmodule
