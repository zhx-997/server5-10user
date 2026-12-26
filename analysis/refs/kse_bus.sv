// SPDX-License-Identifier: MIT
// Replay the KSE parameter file through the upstream loader and SRAM bus.
// The DMA consumer reads only published words, with response stalls.
module kse_bus;
  bit clk,rst_n,start;
  always #5 clk=~clk;
  wire lc,lr,ld,lv,la,le,busy,done;
  wire [31:0] lad,lwd,lrd,base,ptr;
  wire [3:0] lm;
  wire published,dr,dv,de;
  wire [31:0] rd;
  bit running;
  reg [31:0] origin,length;
  reg [31:0] image[0:79007];
  integer req,got,cycle,commits,tx,rx,stall,overlap;
  string file_path;
  wire [31:0] address=origin+4*req;
  wire dc=running && req<length && published && base==origin && address+4<=ptr;
  wire da=(cycle%17!=5 && cycle%17!=6);
  kse_param_loader #(.IMG_WORDS(79008)) load(
    .clk(clk),.rst_n(rst_n),.start(start),.base_addr(origin),.length(length),
    .busy(busy),.done(done),.cmd_valid(lc),.cmd_ready(lr),.cmd_addr(lad),
    .cmd_read(ld),.cmd_wdata(lwd),.cmd_wmask(lm),.rsp_valid(lv),
    .rsp_ready(la),.rsp_err(le),.rsp_rdata(lrd),.wptr());
  kse_sram_sys_wrap path(.clk(clk),.rst_n(rst_n),
    .cpu_cmd_valid(1'b0),.cpu_cmd_ready(),.cpu_cmd_addr(32'b0),.cpu_cmd_read(1'b1),
    .cpu_cmd_wdata(32'b0),.cpu_cmd_wmask(4'b0),.cpu_rsp_valid(),.cpu_rsp_ready(1'b1),
    .cpu_rsp_rdata(),.cpu_rsp_err(),
    .loader_cmd_valid(lc),.loader_cmd_ready(lr),.loader_cmd_addr(lad),.loader_cmd_read(ld),
    .loader_cmd_wdata(lwd),.loader_cmd_wmask(lm),.loader_rsp_valid(lv),.loader_rsp_ready(la),
    .loader_rsp_rdata(lrd),.loader_rsp_err(le),.accel_cmd_valid(dc),.accel_cmd_ready(dr),
    .accel_cmd_addr(address),.accel_cmd_read(1'b1),.accel_cmd_wdata(32'b0),.accel_cmd_wmask(4'b0),
    .accel_rsp_valid(dv),.accel_rsp_ready(da),.accel_rsp_rdata(rd),.accel_rsp_err(de),
    .loader_wptr(ptr),.loader_base(base),.loader_wptr_valid(published),
    .wptr_rd_valid(1'b0),.wptr_rd_ready(),.wptr_rd_rdata());
  always @(negedge clk) cycle++;
  always @(posedge clk) if(rst_n) begin
    if(cycle>1000000) $fatal(1,"KSE bus timeout %0d %0d %0d %0d %h %h",tx,rx,req,got,base,ptr);
    if(dc && dr) begin req<=req+1; if(!done) overlap++; end
    if(dv && !da) stall++;
    if(dv && da) begin
      if(got>=req || de || rd!==image[got])
        $fatal(1,"KSE DMA word %0d sent=%0d got=%h want=%h error=%b",got,req,rd,image[got],de);
      got<=got+1;
    end
    if(lc && lr) begin
      if(lad==32'h40080004) begin
        if(lwd!=origin+4*commits || tx!=rx) $fatal(1,"early KSE publication");
      end else if(lad<32'h40080000) begin
        if(ld || lm!=15 || lad!=origin+4*commits || lwd!==image[commits]) $fatal(1,"loader word");
        commits++;
      end
      tx++;
    end
    if(lv && la) begin
      if(le) $fatal(1,"loader response");
      rx++;
    end
  end
  task automatic replay(input int addr,input int n);
    @(negedge clk);
    start=1; origin=addr; length=n; running=0; req=0; got=0; commits=0; tx=0; rx=0;
    @(negedge clk); start=0;
    // The first accepted doorbell establishes a new epoch, including restart.
    do @(negedge clk); while(rx==0);
    running=1;
    while(!done || got!=n) @(negedge clk);
    running=0;
    if(commits!=n || tx!=rx || req!=n || base!=origin || ptr!=origin+4*n)
      $fatal(1,"KSE final counters");
    $display("KSE_BUS base=%h loaded=%0d reads=%0d requests=%0d replies=%0d",origin,commits,got,tx,rx);
  endtask
  initial begin
    if(!$value$plusargs("LOADER_IMAGE=%s",file_path)) $fatal(1,"missing KSE image");
    $readmemh(file_path,image);
    cycle=0;stall=0;overlap=0;
    repeat(6) @(negedge clk); rst_n=1;
    replay(32'h40001000,4096);
    replay(32'h40000000,79008);
    replay(32'h40002000,0);
    replay(32'h40003000,1031);
    if(stall==0 || overlap==0) $fatal(1,"coverage");
    $display("KSE_BUS_PASS stalls=%0d overlapped_reads=%0d",stall,overlap);
    $finish;
  end
endmodule
