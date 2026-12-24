// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module tb_ingress;
  reg clk=0,rst_n=0;
  always #5 clk=~clk;
  reg hv=0,cv=0,ht=1,ct=1,ready=0,rsp=0,err=0;
  reg [31:0] ha=32'ha0000040,hd=32'h4b74b400,ca=32'ha0005000;
  wire hr,cr,hs,cs,he,ce,v,rd,take;
  wire [31:0] addr,data,ho,co;
  wire [3:0] mask;
  kwt_system_ingress dut(
    .clk(clk),.rst_n(rst_n),
    .host_valid(hv),.host_read(1'b0),.host_take(ht),.host_addr(ha),
    .host_data(hd),.host_mask(4'hf),.host_ready(hr),.host_rsp(hs),
    .host_err(he),.host_result(ho),
    .cpu_valid(cv),.cpu_read(1'b1),.cpu_take(ct),.cpu_addr(ca),
    .cpu_data(32'd0),.cpu_mask(4'h0),.cpu_ready(cr),.cpu_rsp(cs),
    .cpu_err(ce),.cpu_result(co),
    .bus_valid(v),.bus_read(rd),.bus_take(take),.bus_addr(addr),
    .bus_data(data),.bus_mask(mask),.bus_ready(ready),.bus_rsp(rsp),
    .bus_err(err),.bus_result(32'hc001cafe));
  task automatic tick;
    @(negedge clk);
  endtask
  task automatic marker(input integer n,input bit fail);
    hd=32'h4b74b400+n; hv=1; ready=1; #1;
    if({hr,cr,v,rd}!==4'b1010 || addr!==ha || data!==hd) $fatal(1,"marker");
    tick(); hv=0; rsp=1; err=fail; ht=0; #1;
    if(!hs || cs || take || v || he!==fail) $fatal(1,"response held");
    tick(); ht=1; #1;
    if(!take || cr) $fatal(1,"early weight read");
    tick(); rsp=0; err=0; ready=0;
  endtask
  initial begin
    repeat(2) tick(); rst_n=1; cv=1; #1;
    if(v) $fatal(1,"reset released weights");
    marker(1,0); marker(0,0); marker(2,0); marker(1,1);
    #1; if(v) $fatal(1,"invalid progress");
    marker(1,0); #1;
    if(!v || !rd || addr!==ca) $fatal(1,"missing release");
    tick(); hv=1; hd=32'h4b74b402; #1;
    if(!v || !rd || addr!==ca) $fatal(1,"grant changed");
    tick(); ready=1; #1;
    if({hr,cr}!==2'b01) $fatal(1,"grant");
    tick(); rsp=1; ct=0; #1;
    if(!cs || hs || v || take || co!==32'hc001cafe) $fatal(1,"owner");
    tick(); ct=1; #1;
    if(!take || !hr || cr || !cs || hs) $fatal(1,"turnover");
    tick(); hv=0; ca=32'ha0006000; #1;
    if(!hs || cs || cr || v) $fatal(1,"same-edge release");
    tick(); rsp=0; #1;
    if(!cr || addr!==ca) $fatal(1,"next panel");
    tick(); rst_n=0; #1;
    if(v || cs || hs || take || cr || hr) $fatal(1,"reset");
    tick(); rst_n=1; #1;
    if(v || cr) $fatal(1,"stale panel");
    $display("P8_INGRESS_PASS");
    $finish;
  end
endmodule
