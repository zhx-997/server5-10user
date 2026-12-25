// Exercise the SAME single-outstanding ICB master as the SoC with a synthetic target.
// Variable command and response delay is covered for the acknowledged transport.
// The fixed-rate measurements use the real GPIO pads in soc/gpio72/tb.sv.
`timescale 1ns/1ps
module dma_stalls;
  reg clk=0,rst_n=0,start=0;
  always #5 clk=~clk;
  reg [6:0] command;
  wire valid,ready,rd,ret,err,done,scrub;
  wire [31:0] addr,data,rdata,status;
  wire [9:0] scrub_addr;
  wire cv,cr,read,rv,rr,idle;
  wire [1:0] size;
  wire [31:0] a,d;
  reg [31:0] q;
  reg fault=0,pending=0,grant=0;
  integer delay_count=0,seed=12345,stall_cycles=0,wait_cycles=0;
  assign cr=grant && (!pending || (rv && rr));
  assign rv=pending && delay_count==0;
  gpio72_dma dma(.clk(clk),.rst_n(rst_n),.start(start),.command(command),
    .req_valid(valid),.req_ready(ready),.addr(addr),.data(data),.rd(rd),
    .ret_valid(ret),.ret_err(err),.rdata(rdata),.done(done),.status(status),
    .scrub(scrub),.scrub_addr(scrub_addr));
  kwt43_icb_master icb(.clk(clk),.rst_n(rst_n),.req_valid(valid),.req_ready(ready),
    .req_addr(addr),.req_wdata(data),.req_read(rd),.ret_valid(ret),.ret_ready(1'b1),
    .ret_rdata(rdata),.ret_err(err),.cmd_valid(cv),.cmd_ready(cr),.cmd_addr(a),
    .cmd_wdata(d),.cmd_read(read),.cmd_size(size),.rsp_valid(rv),.rsp_ready(rr),
    .rsp_rdata(q),.rsp_err(fault),.idle(idle));
  reg [31:0] frame[0:20736],dest[0:20735],sig;
  integer n=0,step=0,inj=0,rounds=0;
  reg stalled=0;
  reg [64:0] held;
  task automatic add(input [31:0] target, input [31:0] payload);
    begin
      frame[n]=payload;dest[n]=target;
      sig={sig[26:0],sig[31:27]}^payload;n=n+1;
    end
  endtask
  task automatic prepare(input integer xlen,input integer wlen);
    begin
      n=0;sig=32'h5163d924;
      for(integer s=0;s<4;s=s+1)
        for(integer j=0;j<xlen+9;j=j+1)
          add(32'ha0001000+s*4096+j*4,j==0?xlen:$random(seed));
      for(integer s=0;s<64;s=s+1)
        for(integer j=0;j<wlen+2;j=j+1)
          add(32'ha0005000+s*1024+j*4,j==0?wlen:$random(seed));
      for(integer j=0;j<256;j=j+1) add(32'ha0016000+j*4,$random(seed));
      frame[n]=sig;
    end
  endtask
  always @(posedge clk) begin
    grant <= ($urandom(seed)%4)!=0;
    if(stalled && (!cv || {a,d,read}!==held))$fatal(1,"ICB changed during stall");
    stalled<=cv&&!cr;held<={a,d,read};
    if(cv&&!cr)stall_cycles<=stall_cycles+1;
    if(pending&&delay_count>0)begin delay_count<=delay_count-1;wait_cycles<=wait_cycles+1;end
    if(rv&&rr)pending<=0;
    if(cv&&cr)begin
      if(size!==2)$fatal(1,"bad width");
      pending<=1;delay_count<=$urandom(seed)%6;fault<=step==inj;
      if(step%3==0)begin
        if(!read || a!==32'h10012004 || step>3*n)$fatal(1,"GPIO read");
        q<=frame[step/3];
      end else if(step%3==1) begin
        if(read || a!==32'h10040008 || d!==((step/3)%2==0?48:32))$fatal(1,"ACK");
        q<=0;
      end else begin
        if(read || a!==dest[step/3] || d!==frame[step/3])$fatal(1,"payload index %0d",step/3);
        q<=0;
      end
      step<=step+1;
    end
  end
  task automatic run(input integer inject,input [31:0] expected,input integer transfers);
    begin
      @(negedge clk);step=0;inj=inject;command=7'h42;start=1;
      @(negedge clk);start=0;
      while(!done)@(negedge clk);
      if(status!==expected||step!=transfers||!idle||pending)
        $fatal(1,"status=%h commands=%0d expected=%h/%0d",status,step,expected,transfers);
      rounds=rounds+1;
    end
  endtask
  initial begin
    repeat(5)@(negedge clk);rst_n=1;
    prepare(1,1);run(-1,0,3*n+1);
    for(integer i=0;i<3;i=i+1)run(i,32'h21,i+1);
    run(3*n,32'h21,3*n+1);
    frame[0]=0;run(-1,32'h22,2);
    frame[0]=1001;run(-1,32'h22,2);
    frame[0]=1;frame[40]=161;run(-1,32'h22,122);
    prepare(1000,160);run(-1,0,3*n+1);
    if(stall_cycles<100||wait_cycles<100)$fatal(1,"coverage");
    $display("DMA_STALL_PASS cases=%0d stalls=%0d wait_cycles=%0d",rounds,stall_cycles,wait_cycles);
    $finish;
  end
  initial begin repeat(800000)@(posedge clk);$fatal(1,"timeout");end
endmodule
