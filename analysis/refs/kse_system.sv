// Independent single-sample checker for the public KSE E203 subsystem.
// Each process boots a fresh CPU. Only its firmware is initialized here.
`timescale 1ns/1fs
module kse_system;
  localparam integer WORDS = 1584 + 12*6584;
  localparam integer OUTPUTS = 1584;
  localparam integer Y = 'h60000;
  bit hf,lf,reset_n,start;
  always #3.333333 hf=!hf;
  always #55 lf=!lf;
  wire clk,reset_out,lv,lr,lread,rv,rr,err,busy,complete;
  wire [31:0] la,ld,rd,progress;
  wire [3:0] lm;
  kse_e203_soc_top dut(
    .hfextclk(hf),.lfextclk(lf),.io_pads_aon_erst_n_i_ival(reset_n),
    .io_pads_aon_pmu_dwakeup_n_i_ival(1'b1),.io_pads_bootrom_n_i_ival(1'b0),
    .io_pads_dbgmode0_n_i_ival(1'b1),.io_pads_dbgmode1_n_i_ival(1'b1),.io_pads_dbgmode2_n_i_ival(1'b1),
    .io_pads_jtag_TCK_i_ival(1'b0),.io_pads_jtag_TDI_i_ival(1'b0),.io_pads_jtag_TMS_i_ival(1'b0),
    .io_pads_gpioA_i_ival(32'b0),.io_pads_gpioB_i_ival(32'b0),
    .io_pads_qspi0_dq_0_i_ival(1'b1),.io_pads_qspi0_dq_1_i_ival(1'b1),
    .io_pads_qspi0_dq_2_i_ival(1'b1),.io_pads_qspi0_dq_3_i_ival(1'b1),
    .kse_ldr_cmd_valid(lv),.kse_ldr_cmd_ready(lr),.kse_ldr_cmd_read(lread),
    .kse_ldr_cmd_addr(la),.kse_ldr_cmd_wdata(ld),.kse_ldr_cmd_wmask(lm),
    .kse_ldr_rsp_valid(rv),.kse_ldr_rsp_ready(rr),.kse_ldr_rsp_rdata(rd),
    .kse_ldr_rsp_err(err),.kse_clk(clk),.kse_rst_n(reset_out));

  kse_param_loader #(.IMG_WORDS(WORDS)) sender(
    .clk(clk),.rst_n(reset_out),.start(start),.base_addr(32'd0),.length(WORDS),
    .busy(busy),.done(complete),.wptr(progress),.cmd_valid(lv),.cmd_ready(lr),
    .cmd_read(lread),.cmd_addr(la),.cmd_wdata(ld),.cmd_wmask(lm),.rsp_valid(rv),
    .rsp_ready(rr),.rsp_rdata(rd),.rsp_err(err));

  `define SUB dut.u_e203_subsys_top.u_e203_subsys_main
  `define SYS `SUB.u_kse_sys
  `define CORE `SYS.u_eng.u_kse
  `define ITCM `SUB.u_e203_cpu_top.u_e203_srams.u_e203_itcm_ram.u_e203_itcm_gnrl_ram.g_macro
  `define OUTBANK `SYS.u_shram.u_bank.gen_grp[24]
  reg [63:0] code[0:8191];
  reg [31:0] source[0:WORDS-1],expected[0:OUTPUTS-1];
  bit took[0:WORDS-1],wrote[0:OUTPUTS-1];
  bit ready,requested,finished,read_pending;
  string fw,img,answer;
  integer sample,cycle=0,window_start=-1,window_stop=-1,seen=0,loads=0;
  integer reads=0,writes=0,doorbells=0,commands=0,done=0,events=0,replies=0;
  integer pending_address,fw_words;

  // The open 4096 x 16 models have a logical word array. Four blocks
  // form a 64-bit instruction and the address MSB selects the row.
  for(genvar r=0;r<2;r++) begin: init_row
    for(genvar c=0;c<4;c++) begin: init_lane
      initial begin
        wait(ready);
        for(integer i=0;i<4096;i++)
          `ITCM.g_row[r].g_col[c].u_ram.mem[i]=code[4096*r+i][c*16+:16];
        @(negedge hf);
        for(integer i=0;i<4096;i++)
          if(`ITCM.g_row[r].g_col[c].u_ram.mem[i]!==code[4096*r+i][c*16+:16])
            $fatal(1,"ITCM load row=%0d column=%0d word=%0d",r,c,i);
      end
    end
  end
  wire cpu_fire=`SYS.cpu_cmd_valid && `SYS.cpu_cmd_ready;
  wire dma_fire=`SYS.d_cmd_valid && `SYS.d_cmd_ready;
  wire dma_return=`SYS.d_rsp_valid && `SYS.d_rsp_ready;
  wire store=lv && lr;
  wire [18:0] offset=`SYS.d_cmd_addr[18:0];
  wire [18:0] cpu_offset=`SYS.cpu_cmd_addr[18:0];
  wire [2:0] masters={cpu_fire,store,dma_fire};
  always @(negedge clk) start <= requested && !busy && !complete && !seen;
  always @(posedge clk) if(reset_out && reset_n) begin
    cycle++;
    if(start) seen++;
    if(cycle>400000) $fatal(1,"CPU timeout %0d %0d %0d",loads,reads,writes);
    if(!$onehot0(masters) || ((|masters)!==(`SYS.s_cmd_valid && `SYS.s_cmd_ready))
       || !$onehot0(`SYS.u_shram.u_bank.grp_sel)) $fatal(1,"single-port contract");
    if(rv && rr && err) $fatal(1,"loader response error");
    if(cpu_fire && !`SYS.cpu_cmd_read) begin
      if(cpu_offset=='h7f000) begin
        if(requested || `SYS.cpu_cmd_wdata!==1) $fatal(1,"bad start flag");
        requested=1;
      end
      if(cpu_offset=='h7f004) begin
        if(!requested || finished || `SYS.cpu_cmd_wdata!==32'h600d000c)
          $fatal(1,"bad completion %h",`SYS.cpu_cmd_wdata);
        finished=1;
        window_stop=cycle;
      end
    end
    if(store) begin
      if(window_start<0) window_start=cycle;
      if(lread || lm!==15 || !requested) $fatal(1,"unexpected loader access");
      if(la < WORDS*4) begin
        if(la!==4*loads || ld!==source[loads]) $fatal(1,"input word %0d",loads);
        loads++;
      end else begin
        if(la[31:4]!==28'h4008000 || (la==32'h40080004 && ld>4*loads))
          $fatal(1,"bad progress publication");
        doorbells++;
      end
    end
    if(dma_return) begin
      if(`SYS.d_rsp_err) $fatal(1,"DMA response error");
      if(read_pending && `SYS.d_rsp_rdata!==source[pending_address])
        $fatal(1,"bad data at DMA address %0d",pending_address);
      replies++;
      read_pending=0;
    end
    if(dma_fire) begin
      if(offset[1:0]!=0 || read_pending) $fatal(1,"invalid or outstanding DMA access");
      if(`SYS.d_cmd_read) begin
        if(offset>=4*loads || !`SYS.wptr_valid || offset<`SYS.base ||
           offset+4>`SYS.wptr || took[offset>>2]) $fatal(1,"read address %h",offset);
        pending_address=offset>>2;
        read_pending=1;
        took[pending_address]=1;
        reads++;
      end else begin
        if(offset<Y || offset>=Y+4*OUTPUTS || `SYS.d_cmd_wmask!==15)
          $fatal(1,"output address %h",offset);
        if(wrote[(offset-Y)>>2] || `SYS.d_cmd_wdata!==expected[(offset-Y)>>2])
          $fatal(1,"DMA output %h",offset);
        wrote[(offset-Y)>>2]=1;
        writes++;
      end
    end
    if(`CORE.cmd_valid && `CORE.cmd_ready) begin
      if(`CORE.cmd_layer!==commands[3:0] || `CORE.cmd_in_en!==(commands==0) ||
         `CORE.cmd_out_en!==(commands==11)) $fatal(1,"layer %0d",commands);
      commands++;
    end
    if(`CORE.done) done++;
    if(`SYS.u_eng.layer_evt) events++;
  end

  initial begin
    if(!$value$plusargs("FW=%s",fw) || !$value$plusargs("BOOT_WORDS=%d",fw_words) ||
       !$value$plusargs("LOADER_IMAGE=%s",img) || !$value$plusargs("GOLDEN=%s",answer) ||
       !$value$plusargs("SAMPLE=%d",sample)) $fatal(1,"missing arguments");
    if(fw_words<1 || fw_words>8192) $fatal(1,"firmware length");
    for(integer i=0;i<8192;i++) code[i]=0;
    $readmemh(fw,code,0,fw_words-1);
    $readmemh(img,source);
    $readmemh(answer,expected);
    repeat(20) @(negedge hf);
    ready=1;
    repeat(2) @(negedge hf);
    reset_n=1;
    wait(finished);
    repeat(4) @(negedge clk);
    if(!complete || seen!=1 || loads!=WORDS || reads!=WORDS || writes!=OUTPUTS ||
       replies!=reads+writes || read_pending || commands!=12 || done!=12 || events!=12 ||
       window_start<0 || window_stop<=window_start ||
       doorbells!=2+(WORDS+sender.publish_words-1)/sender.publish_words)
      $fatal(1,"coverage %0d %0d %0d %0d %0d %0d %0d",loads,reads,writes,replies,commands,done,events);
    for(integer i=0;i<WORDS;i++) if(!took[i]) $fatal(1,"missing read %0d",i);
    for(integer j=0;j<OUTPUTS;j++) begin
      if(!wrote[j] || {`OUTBANK.u_ram_hi.mem[j],`OUTBANK.u_ram_lo.mem[j]}!==expected[j])
        $fatal(1,"SRAM mismatch %0d",j);
    end
    $display("KSE_SOC_PASS sample=%0d layers=%0d words=%0d reads=%0d writes=%0d replies=%0d bytes=%0d cycles=%0d",
             sample,events,loads,reads,writes,replies,4*writes,window_stop-window_start);
    $finish;
  end
  initial begin #8000000; $fatal(1,"KSE clock or reset timeout"); end
endmodule
