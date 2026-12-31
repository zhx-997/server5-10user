// SPDX-License-Identifier: MIT
// The ITCM driver can read local status during DMA. Other CPU memory
// and peripheral accesses wait for the grant.
module fc1_bridge #(parameter ROWS=4)(
  input wire clk,rst_n,
`ifdef FC1_STREAM24
  input wire plic_irq,output wire completion_irq,
`endif
  input wire c_valid,c_read,output wire c_ready,input wire [31:0] c_addr,c_data,
  input wire [3:0] c_mask,output wire c_rsp,c_err,input wire c_accept,output wire [31:0] c_rdata,
  input wire g_valid,g_read,output wire g_ready,input wire [31:0] g_addr,g_data,
  input wire [3:0] g_mask,output wire g_rsp,g_err,input wire g_accept,output wire [31:0] g_rdata,
  output wire m_valid,m_read,input wire m_ready,output wire [31:0] m_addr,m_data,
  output wire [3:0] m_mask,input wire m_rsp,m_err,output wire m_accept,input wire [31:0] m_rdata,
  output wire p_valid,p_read,input wire p_ready,output wire [31:0] p_addr,p_data,
  output wire [3:0] p_mask,input wire p_rsp,p_err,output wire p_accept,input wire [31:0] p_rdata
);
  wire active,clean;
  wire [7:0] status;
  wire dv,dr,da,pv,pr;
  wire [31:0] dma_a,dma_d,gpio_a,gpio_d;
  reg local_reply,bad_access;
  reg [31:0] result;
  reg cpu_mem,cpu_ppi;
  // Control occupies the word just beyond the 512 KiB SRAM. Serialize
  // peripheral traffic with a launch so a CPU reply cannot reach the DMA.
  wire control=c_addr==32'ha0080000;
  wire ctl_ready=!local_reply && !cpu_mem && (c_read || (!cpu_ppi && !g_valid));
  wire ctl_fire=c_valid && control && ctl_ready;
  wire bad=!c_read && (active || c_mask!=4'hf);
  wire launch=ctl_fire && !c_read && !bad;
`ifdef FC1_STREAM24
  // Keep the event pending even when completion precedes WFI. A busy
  // status read cannot acknowledge a task that finishes on the same edge.
  reg armed;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) armed<=0;
    else if(launch) armed<=1;
    else if(ctl_fire && c_read && !active) armed<=0;
  end
  assign completion_irq=plic_irq || (armed && !active);
`endif
  wire bypass=!active && !local_reply && !cpu_mem && !control;
  assign c_ready=control?ctl_ready:bypass && m_ready;
  assign c_rsp=local_reply || (cpu_mem && m_rsp);
  assign c_err=local_reply?bad_access:m_err;
  assign c_rdata=local_reply?result:m_rdata;
  assign m_valid=active?dv:bypass && c_valid;
  assign m_read=active?dr:c_read;
  assign m_addr=active?dma_a:c_addr;
  assign m_data=active?dma_d:c_data;
  assign m_mask=active?(dr?4'h0:4'hf):c_mask;
  assign m_accept=active?da:cpu_mem && c_accept;
  assign g_ready=!active && !cpu_ppi && p_ready;
  assign g_rsp=cpu_ppi && p_rsp;
  assign g_rdata=p_rdata;
  assign g_err=p_err;
  assign p_valid=active?pv:g_valid && !cpu_ppi;
  assign p_read=active?pr:g_read;
  assign p_addr=active?gpio_a:g_addr;
  assign p_data=active?gpio_d:g_data;
  assign p_mask=active?(pr?4'h0:4'hf):g_mask;
  assign p_accept=active || (cpu_ppi && g_accept);
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin local_reply<=0; cpu_mem<=0; cpu_ppi<=0; end
    else begin
      if(ctl_fire) local_reply<=1;
      else if(c_accept) local_reply<=0;
      if(!active && m_valid && m_ready) cpu_mem<=1;
      else if(cpu_mem && m_rsp && c_accept) cpu_mem<=0;
      if(g_valid && g_ready) cpu_ppi<=1;
      else if(g_rsp && g_accept) cpu_ppi<=0;
    end
  end
  always @(posedge clk) if(ctl_fire) begin
    result<={16'b0,status,6'b0,clean,active};
    bad_access<=bad;
  end
  fc1_engine #(.ROWS(ROWS)) accel(.clk(clk),.rst_n(rst_n),.launch(launch),.cfg(c_data),
`ifdef FC1_STREAM24
    .cpu_store(c_valid && c_ready && !c_read && !control),
`endif
    .active(active),.clean(clean),.status(status),
    .m_valid(dv),.m_ready(m_ready),.m_addr(dma_a),.m_data(dma_d),.m_read(dr),
    .m_rsp(active && m_rsp),.m_err(m_err),.m_accept(da),.m_rdata(m_rdata),
    .p_valid(pv),.p_ready(p_ready),.p_addr(gpio_a),.p_data(gpio_d),.p_read(pr),
    .p_rsp(active && p_rsp),.p_err(p_err),.p_rdata(p_rdata));
endmodule
