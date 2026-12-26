// Exercise the released accelerator, including its compressed source path.
// The memory endpoint accepts one 32-bit operation per cycle. No CPU is timed.
module RAMSP128X16(output wire [15:0] Q,input wire CLK,CEN,GWEN,RET1N,
    input wire [6:0] A,input wire [15:0] D,WEN,input wire [2:0] EMA,input wire [1:0] EMAW);
  RAMSP128X16_beh ram(.*);
endmodule
module RAMSP1024X16(output wire [15:0] Q,input wire CLK,CEN,GWEN,RET1N,
    input wire [9:0] A,input wire [15:0] D,WEN,input wire [2:0] EMA,input wire [1:0] EMAW);
  RAMSP1024X16_beh ram(.*);
endmodule
module mgpr_tb;
  bit clk,rst_n,start;
  always #5 clk=~clk;
  wire cv,cr,rd,rr,ctl_ready,ctl_valid,ctl_error;
  wire [31:0] a,wd,ctl_data;
  wire [3:0] mask;
  bit rv;
  reg [31:0] rdata;
  integer sent,reads,writes,cycles,xcount,pcount;
  reg [31:0] length[0:0],payload[0:11679],memory[0:131071];
  reg [16:0] address[0:11679];
  reg [15:0] golden[0:25343];
  bit written[0:12671];
  wire loading=sent<length[0];
  wire [16:0] idx=a[18:2];
  wire [16:0] yi=idx-16384;
  string dir,folder;
  assign cr=rst_n && (!rv || rr);
  kwt_encoder_accelerator dut(
    .clk(clk),.rst_n(rst_n),.icb_cmd_valid(start),.icb_cmd_ready(ctl_ready),
    .icb_cmd_addr(8'h48),.icb_cmd_read(1'b0),.icb_cmd_wdata(32'd1),.icb_cmd_wmask(4'hf),
    .icb_rsp_valid(ctl_valid),.icb_rsp_ready(1'b1),.icb_rsp_rdata(ctl_data),.icb_rsp_err(ctl_error),
    .ld_cmd_valid(cv),.ld_cmd_ready(cr),.ld_cmd_addr(a),.ld_cmd_read(rd),.ld_cmd_wdata(wd),
    .ld_cmd_wmask(mask),.ld_rsp_valid(rv),.ld_rsp_ready(rr),.ld_rsp_rdata(rdata),
    .input_committed(xcount[11:0]),.parameter_committed(pcount[13:0]),
    .host_loading(loading),.ld_rsp_err(1'b0));

  always @(posedge clk) begin
    if(!rst_n) begin
      sent=0; reads=0; writes=0; cycles=0; xcount<=0; pcount<=0; rv<=0;
      for(int n=0;n<12672;n++) written[n]=0;
    end else begin
      cycles++;
      if(cycles>200000 || dut.error || (ctl_valid && ctl_error))
        $fatal(1,"MGPR timeout/error sent=%0d reads=%0d writes=%0d",sent,reads,writes);
      if(rv && rr) rv<=0;
      if(cv && cr) begin
        if(a[31:19]!=13'h1400 || a[1:0]!=0) $fatal(1,"MGPR address %h",a);
        rv<=1;
        if(rd) begin
          if(!(idx<xcount || (idx>=32768 && idx<32768+pcount)))
            $fatal(1,"uncommitted read %h",a);
          rdata<=memory[idx]; reads++;
        end else begin
          if(mask!=15 || yi>=12672 || written[yi]) $fatal(1,"MGPR write %h",a);
          if(wd!=={golden[2*yi+1],golden[2*yi]}) $fatal(1,"MGPR result %0d got=%h",yi,wd);
          written[yi]=1; memory[idx]<=wd; writes++;
        end
      end else if(loading) begin
        // The accelerator exposes a 12-bit committed count. The reference
        // SoC's arbiter stops at 3168. Report every image outside that subset.
        if(address[sent]==xcount && xcount<4095) xcount<=xcount+1;
        else if(address[sent]==32768+pcount && pcount<8512) pcount<=pcount+1;
        else $fatal(1,"MGPR host image order %0d",sent);
        memory[address[sent]]<=payload[sent];
        sent++;
      end
    end
  end
  initial begin
    if(!$value$plusargs("VEC=%s",dir)) $fatal(1,"missing VEC");
    for(int l=0;l<12;l++) begin
      rst_n=0;
      folder=$sformatf("%s/layer%02d/",dir,l);
      $readmemh({folder,"count.hex"},length);
      if(length[0]==0 || length[0]>11680) $fatal(1,"length");
      $readmemh({folder,"addresses.hex"},address,0,length[0]-1);
      $readmemh({folder,"payload.hex"},payload,0,length[0]-1);
      $readmemh({folder,"expected.hex"},golden);
      repeat(4) @(negedge clk);
      rst_n=1; start=1;
      @(posedge clk); if(!ctl_ready) $fatal(1,"command blocked");
      @(negedge clk); start=0;
      while(!dut.done) @(negedge clk);
      if(loading || reads!=sent || writes!=12672 || dut.error || rv) $fatal(1,"transfer count");
      for(int j=0;j<12672;j++)
        if(!written[j] || memory[j+16384]!=={golden[2*j+1],golden[2*j]})
          $fatal(1,"MGPR readback %0d",j);
      $display("MGPR layer=%0d words=%0d reads=%0d outputs=%0d cycles=%0d x=%0d fits_arbiter=%0d",
               l,sent,reads,writes,cycles,xcount,xcount<=3168);
    end
    $display("MGPR_PASS layers=12 words=152064");
    $finish;
  end
endmodule
