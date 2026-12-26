`timescale 1ns/1ps
// Drive the two ICB command interfaces independently. All successful
// transactions use the actual four-stream packets from layer zero.
module loader_tb;
  bit clk,rst_n,start,clear,fast;
  always #5 clk=~clk;
  logic [7:0] period=5;
  wire [7:0] fault;
  wire abort_run=fault!=0;
  wire p_valid,p_read,valid,scrub,x_done,done,idle;
  wire [9:0] scrub_addr;
  wire [4:0] panels;
  wire [31:0] p_addr,p_data,addr,data;
  bit p_ready,p_rsp,p_err,ready,ack;
  reg [31:0] p_rdata;
  fc1_loader dut(.*);
  reg [31:0] x[0:4095],w[0:16383],b[0:255];
  reg [31:0] payload[0:20760],values[0:20735],dest[0:20735],sig,rng;
  integer boundary[0:16];
  integer source,words,reads,sent,accepted,acknowledged,delay_count,signals;
  integer data_wait,periph_wait,mode,ticks,wipes;
  bit pending,held,held_p;
  reg [63:0] stalled;
  reg [64:0] stalled_p;
  string vector_path;
  task automatic append(input [31:0] a,v);
    dest[words]=a;values[words]=v;words++;
    payload[source]=v;source++;
    sig={sig[26:0],sig[31:27]}^v;
  endtask
  task automatic finish_group(input integer group_id);
    boundary[group_id]=words;
    payload[source]=sig;source++;
    sig=32'h5163d924;
  endtask
  always @(negedge clk) begin
    rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};
    p_ready=rst_n && !pending && (mode==4 ? ticks>10 : rng[2]);
    ready=rst_n && accepted-acknowledged<4 && rng[5:4]==2;
    ack=rst_n && accepted!=acknowledged && rng[10:9]==1;
    p_rsp=rst_n && pending && delay_count==0;
    if(pending && delay_count>0) delay_count--;
  end
  always @(posedge clk) begin
    if(!rst_n) begin
      pending=0;accepted=0;acknowledged=0;delay_count=0;
      reads=0;signals=0;ticks=0;wipes=0;held=0;held_p=0;p_err=0;
    end else begin
      ticks++;
      if(ticks>750000)$fatal(1,"timeout mode=%0d",mode);
      if(held && !abort_run && (!valid || {addr,data}!==stalled))$fatal(1,"stalled SRAM payload");
      if(held_p && (!p_valid || {p_read,p_addr,p_data}!==stalled_p))$fatal(1,"stalled PPI payload");
      held=valid && !ready; held_p=p_valid && !p_ready;
      if(held)begin stalled={addr,data};data_wait++;end
      if(held_p)begin stalled_p={p_read,p_addr,p_data};periph_wait++;end
      if(p_rsp)pending=0;
      if(p_valid && p_ready)begin
        if(pending)$fatal(1,"second peripheral request");
        pending=1;delay_count=rng[15:13];
        p_err=mode==2 && reads==3;
        if(p_read)begin
          if(p_addr!=32'h10012004 || reads>=source)$fatal(1,"unexpected GPIO read");
          p_rdata=payload[reads];
          if(mode==1 && reads==0)p_rdata=0;
          if(mode==3 && reads==boundary[0])p_rdata=p_rdata^1;
          if(mode==6 && reads==0)p_rdata=1001;
          reads++;
        end else begin
          if(p_addr!=32'h10040008 || p_data[4]===signals[0])$fatal(1,"GPIO ACK");
          signals++;
        end
      end
      if(ack)acknowledged++;
      if(valid && ready)begin
        if(clear)begin
          if(data!==0)$fatal(1,"nonzero scrub");
          if(scrub)begin
            if(scrub_addr!=wipes)$fatal(1,"scrub order");
            wipes++;
          end
        end else if(mode==0 && (addr!==dest[accepted] || data!==values[accepted]))
          $fatal(1,"packet word=%0d",accepted);
        accepted++;
      end
      if(x_done && acknowledged<boundary[0])$fatal(1,"early X");
      if(panels!=0 && acknowledged<boundary[panels])$fatal(1,"early weights");
    end
  end
  task automatic exercise(input integer which,input [7:0] expected);
    rst_n=0;start=0;clear=which==5;fast=which==4;mode=which;
    repeat(4)@(negedge clk);
    rst_n=1;start=1;
    @(negedge clk);start=0;
    while(!done && fault==0)@(negedge clk);
    while(!idle)@(negedge clk);
    if(fault!==expected || accepted!=acknowledged || pending)$fatal(1,"mode=%0d fault=%h",which,fault);
    if(!which && (reads!=source || accepted!=words || panels!=16 || !x_done ||
       signals!=words+16))$fatal(1,"incomplete");
    if(expected!=0 && (x_done||panels!=0||done))$fatal(1,"damaged packet released");
    if(clear && (accepted!=37128 || wipes!=1024))$fatal(1,"scrub count");
    $display("CHECK mode=%0d status=%h stores=%0d reads=%0d",which,fault,accepted,reads);
  endtask
  initial begin
    if(!$value$plusargs("VEC=%s",vector_path)) $fatal(1,"missing VEC");
    $readmemh({vector_path,"/layer00_x.hex"},x);
    $readmemh({vector_path,"/layer00_w.hex"},w);
    $readmemh({vector_path,"/layer00_b.hex"},b);
    rng=32'h21ca076d;data_wait=0;periph_wait=0;
    sig=32'h5163d924;source=0;words=0;
    for(int j=0;j<4;j++)for(int i=0;i<x[j*1024]+9;i++)
      append(32'ha0001000+j*4096+i*4,x[j*1024+i]);
    finish_group(0);
    for(int g=0;g<16;g++)begin
      for(int j=4*g;j<4*g+4;j++)for(int i=0;i<w[j*256]+2;i++)
        append(32'ha0005000+j*1024+i*4,w[j*256+i]);
      for(int i=g*16;i<g*16+16;i++)append(32'ha0016000+4*i,b[i]);
      finish_group(g+1);
    end
    exercise(5,0);
    exercise(0,0);
    exercise(1,8'h22);
    exercise(2,8'h21);
    exercise(3,8'h23);
    exercise(4,8'h28);
    exercise(6,8'h22);
    if(data_wait==0 || periph_wait==0)$fatal(1,"no stalls");
    $display("LOADER_PASS cases=7 memory_wait=%0d gpio_wait=%0d",data_wait,periph_wait);
    $finish;
  end
endmodule
