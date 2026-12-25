`timescale 1ns/1fs
`include "e203_defines.v"
module tb_gpio72;
  reg hfclk=0,lfclk=0,external_reset_n=0,bootrom_n=1;
  wire clk,rst_n;
  always #3.333333333 hfclk=~hfclk;
  always #15258.7890625 lfclk=~lfclk;
  integer cycles=0,nice_requests=0,last_write_cycle=0,last_response_cycle=0;
  integer nice_start_cycle=0,nice_elapsed_cycles=0,nice_reads=0,nice_writes=0;
  integer total_nice_cycles=0,total_nice_reads=0,total_nice_writes=0;
  integer total_workload_cycles=0;
  always @(posedge clk)cycles<=cycles+1;
  reg iv=0,iread=0;
  wire ir,irv,ire;
  reg [17:0] ia=0;
  reg [31:0] id=0;
  wire [31:0] ird;
  reg [31:0] gpa=0,gpb=0;
  wire [31:0] pins,oe;
  integer itcm_responses=0;
  reg captured_itcm_error;
  always @(posedge clk) if(rst_n&&irv)begin
    captured_itcm_error<=ire;
    itcm_responses<=itcm_responses+1;
  end
  kwt_e203_soc_top dut(
    .hfextclk(hfclk),.lfextclk(lfclk),.sys_clk(clk),.sys_rst_n(rst_n),
    .itcm_cmd_valid(iv),.itcm_cmd_ready(ir),.itcm_cmd_read(iread),
    .itcm_cmd_addr(ia),.itcm_cmd_wdata(id),.itcm_cmd_wmask(4'hf),
    .itcm_rsp_valid(irv),.itcm_rsp_ready(1'b1),.itcm_rsp_err(ire),.itcm_rsp_rdata(ird),
    .io_pads_jtag_TCK_i_ival(1'b0),.io_pads_jtag_TMS_i_ival(1'b1),.io_pads_jtag_TDI_i_ival(1'b1),
    .io_pads_gpioA_i_ival(gpa),.io_pads_gpioB_i_ival(gpb),
    .io_pads_gpioB_o_oval(pins),.io_pads_gpioB_o_oe(oe),
    .io_pads_qspi0_dq_0_i_ival(1'b1),.io_pads_qspi0_dq_1_i_ival(1'b1),
    .io_pads_qspi0_dq_2_i_ival(1'b1),.io_pads_qspi0_dq_3_i_ival(1'b1),
    .io_pads_aon_erst_n_i_ival(external_reset_n),
    .io_pads_dbgmode0_n_i_ival(1'b1),.io_pads_dbgmode1_n_i_ival(1'b1),.io_pads_dbgmode2_n_i_ival(1'b1),
    .io_pads_bootrom_n_i_ival(bootrom_n),.io_pads_aon_pmu_dwakeup_n_i_ival(1'b1)
  );

  task automatic itcm_write(input integer word_index,input [31:0] data);
    integer target,started;
    begin
      @(negedge clk);target=itcm_responses+1;started=cycles;iv=1;ia=4*word_index;id=data;
      do begin
        @(posedge clk);
        if(cycles-started>64)$fatal(1,"ITCM_COMMAND_TIMEOUT index=%0d ready=%b",word_index,ir);
      end while(ir!==1'b1);
      @(negedge clk);iv=0;
      while(itcm_responses<target)begin
        @(negedge clk);
        if(cycles-started>64)$fatal(1,"ITCM_RESPONSE_TIMEOUT index=%0d valid=%b responses=%0d",word_index,irv,itcm_responses);
      end
      if(captured_itcm_error!==0)$fatal(1,"ITCM load error index=%0d",word_index);
    end
  endtask

  `define CPU dut.u_e203_subsys_top.u_e203_subsys_main.u_e203_cpu_top.u_e203_cpu
  `define NICE `CPU
  wire [31:0] ba=dut.sysmem_icb_cmd_addr;
  wire [31:0] bd=dut.sysmem_icb_cmd_wdata;
  wire fire=dut.sysmem_icb_cmd_valid&&dut.sysmem_icb_cmd_ready;
  wire [16:0] wi=ba[18:2];
  wire [31:0] na=`NICE.nice_icb_cmd_addr;
  wire nc=`NICE.nice_icb_cmd_valid&&`NICE.nice_icb_cmd_ready;
  wire nr=`NICE.nice_icb_rsp_valid&&`NICE.nice_icb_rsp_ready;
  localparam [31:0] X=32'ha0001000,W=32'ha0005000,B=32'ha0016000,Y=32'ha0018000,D=32'ha0000200;
  reg [31:0] firmware[0:4095],xx[0:4095],ww[0:16383],bb[0:255],yy[0:12671];
  reg [31:0] frame[0:20736],dest[0:20735],signature;
  integer layer,mode,count,period,first,nlayers,start_cycle,loaded,launched,done_at;
  integer written=0,seen_y=0,greads=0,acks=0,reads=0,cleared=0,prev_get=0;
  integer total=0,total_load=0,total_words=0,limit=0;
  bit measure=0,y_pending=0,bad_check=0,probe=0;
  bit fresh[0:131071];
  string vec,fw;
  task automatic append_word(input [31:0] address,input [31:0] payload);
    dest[count]=address;
    frame[count]=payload;
    signature={signature[26:0],signature[31:27]}^payload;
    count=count+1;
  endtask
  task automatic make_frame;
    integer base,n;
    begin
      $readmemh($sformatf("%s/layer%02d_x.hex",vec,layer),xx);
      $readmemh($sformatf("%s/layer%02d_w.hex",vec,layer),ww);
      $readmemh($sformatf("%s/layer%02d_b.hex",vec,layer),bb);
      $readmemh($sformatf("%s/layer%02d_y.hex",vec,layer),yy);
      count=0; signature=32'h5163d924;
      for(integer j=0;j<4;j++)begin
        base=1024*j;n=(mode==2)?1024:xx[base]+9;
        if(n<10||n>1024)$fatal(1,"invalid X length");
        for(integer i=0;i<n;i++)append_word(X+4*(base+i),xx[base+i]);
      end
      for(integer j=0;j<64;j++)begin
        base=256*j;n=(mode==2)?256:ww[base]+2;
        if(n<3||n>256)$fatal(1,"invalid W length");
        for(integer i=0;i<n;i++)append_word(W+4*(base+i),ww[base+i]);
      end
      for(integer i=0;i<256;i++)append_word(B+4*i,bb[i]);
      frame[count]=signature^bad_check;
      // 标定仅送常数帧并测读间隔，独立于任何性能运行。
      if(probe) for(integer i=0;i<32;i++) frame[i]=100;
    end
  endtask
  // 观察信号只用于独立计数和报错。发送端仅观察 GPIOB 引脚。
  always @(posedge clk) begin
    if(limit!=0 && cycles>limit)
      $fatal(1,"TIMEOUT pins=%h pc=%h addr=%h words=%0d clear=%0d",pins,`CPU.u_e203_core.u_e203_exu.u_e203_exu_commit.alu_cmt_i_pc,na,written,cleared);
    if(rst_n && oe[31] && pins[31] && !bad_check)
      $fatal(1,"CPU_ERROR status=%h words=%0d",pins,written);
    if(rst_n && nr && `NICE.nice_icb_rsp_err) $fatal(1,"ICB error");
    if(rst_n && fire && !dut.sysmem_icb_cmd_read && !measure) begin
      if(bd!==0 || dut.sysmem_icb_cmd_wmask!==15) $fatal(1,"bad clear");
      if(ba!==(cleared<20480 ? X+4*cleared :
               cleared<20736 ? B+4*(cleared-20480) :
               cleared<37120 ? Y+4*(cleared-20736) : D+4*(cleared-37120)))$fatal(1,"clear address %h",ba);
      cleared<=cleared+1;
    end
    if(measure)begin
      if(`NICE.nice_req_valid && `NICE.nice_req_ready)begin
        if(`NICE.nice_req_inst[31:25]==7'h40) launched<=cycles;
        if(`NICE.nice_req_inst[31:25]==7'h41) $fatal(1,"late clear");
      end
      if(nr && y_pending) begin done_at<=cycles; y_pending<=0; end
      if(nc)begin
        if(`NICE.nice_icb_cmd_size!==2'b10)$fatal(1,"ICB width");
        if(na==32'h10012004 && `NICE.nice_icb_cmd_read)begin
          if(probe && greads==20)begin
            $display("CADENCE %0d",cycles-prev_get);$finish;
          end
          if(greads<6 && layer==first) $display("GET index=%0d cycle=%0d delta=%0d",greads,cycles,cycles-prev_get);
          greads<=greads+1;prev_get<=cycles;
        end else if(na==32'h10040008 && !`NICE.nice_icb_cmd_read)acks<=acks+1;
        else if(na[31:19]!=13'h1400)$fatal(1,"NICE route %h",na);
        if(!`NICE.nice_icb_cmd_read && na>=Y && na<Y+50688) y_pending<=1;
      end
      if(fire)begin
        if(ba[31:19]!==13'h1400||ba[1:0]!==0)$fatal(1,"unaligned or invalid");
        if(dut.sysmem_icb_cmd_read)begin
          if(!fresh[wi])$fatal(1,"stale read %h",ba);
          reads<=reads+1;
        end else begin
          if(dut.sysmem_icb_cmd_wmask!==15 || fresh[wi])$fatal(1,"duplicate/partial %h",ba);
          fresh[wi]=1;
          if(ba>=Y)begin
            if(ba>=Y+50688 || bd!==yy[(ba-Y)>>2])$fatal(1,"bad result %h data=%h",ba,bd);
            seen_y<=seen_y+1;
          end else if(ba>=X)begin
            if(written>=count || ba!==dest[written] || bd!==frame[written])
              $fatal(1,"LOAD index=%0d got=%h:%h expected=%h:%h gap=%0d",written,ba,bd,dest[written],frame[written],cycles-prev_get);
            written<=written+1;
            if(written==count-1)loaded<=cycles;
          end else if(ba<D || ba>=D+32)$fatal(1,"unexpected write %h",ba);
        end
      end
    end
  end
  task automatic until_pins(input [31:0] value);
    while((pins & oe)!==value) @(negedge clk);
  endtask
  task automatic send_frame;
    bit ack;
    begin
      ack=0; gpa=layer; gpb=1+2*mode;
      until_pins(256);
      gpb=0;gpa=frame[0];
      for(integer i=1;i<=count;i++)begin
        if(mode==3 ? i==1 : (mode!=1 || (i-1)%32==0))begin
          ack=!ack;
          while(pins[4]!==ack) @(negedge clk);
        end else repeat(period)@(negedge clk);
        gpa=frame[i];
      end
    end
  endtask
  initial begin
    if(!$value$plusargs("VEC=%s",vec)||!$value$plusargs("FW=%s",fw)||
       !$value$plusargs("MODE=%d",mode)||!$value$plusargs("PERIOD=%d",period)||
       !$value$plusargs("FIRST=%d",first)||!$value$plusargs("LAYERS=%d",nlayers))$fatal(1,"arguments");
    probe=$test$plusargs("PROBE");
    bad_check=$test$plusargs("BAD_CHECK");
    for(integer i=0;i<4096;i++) firmware[i]=0;
    $readmemh(fw,firmware);
    repeat(32)@(negedge lfclk);external_reset_n=1;
    wait(rst_n===1'b1);
    @(negedge hfclk);external_reset_n=0;
    wait(rst_n===1'b0);
    repeat(32)@(negedge lfclk);external_reset_n=1;
    wait(rst_n===1'b1);
    for(integer i=0;i<4096;i++)itcm_write(i,firmware[i]);
    @(negedge hfclk);external_reset_n=0;bootrom_n=0;
    repeat(32)@(negedge lfclk);external_reset_n=1;
    wait(rst_n===1'b1);
    $display("BOOT start=%0d",cycles);
    limit=cycles+2000000;
    for(layer=first;layer<first+nlayers;layer++)begin
      make_frame();
      until_pins(32);
      if(cleared!=37128)$fatal(1,"CLEAR count=%0d",cleared);
      cleared=0; written=0; seen_y=0; greads=0; acks=0; reads=0;
      loaded=0;launched=0;done_at=0;for(integer i=0;i<131072;i++)fresh[i]=0;
      start_cycle=cycles;measure=1;
      send_frame();
      if(bad_check) begin
        until_pins(32'h80023000);
        if(seen_y!=0||launched!=0)$fatal(1,"accepted corrupt frame");
        $display("BAD_CHECK_REJECTED");$finish;
      end else begin
        until_pins(1024);
        measure=0;
        if(written!=count||greads!=count+1||acks!=(mode==3?1:mode==1?(count+31)/32:count)||
           seen_y!=12672||y_pending||launched<=loaded||done_at<=launched)
           $fatal(1,"coverage %0d %0d %0d %0d %0d %0d %0d",written,greads,acks,seen_y,loaded,launched,done_at);
        for(integer i=0;i<16384;i++)begin
          if(i<12672)begin
            if(dut.u_shared_sram.u_storage.mem[(Y[18:2])+i]!==yy[i])$fatal(1,"stored Y %0d",i);
          end else if(dut.u_shared_sram.u_storage.mem[(Y[18:2])+i]!==0)$fatal(1,"guard");
        end
        $display("GPIO_TASK layer=%0d mode=%0d words=%0d acks=%0d reads=%0d writes=%0d load=%0d dispatch=%0d compute=%0d cycles=%0d",layer,mode,count,acks,reads,seen_y,loaded-start_cycle+1,launched-loaded-1,done_at-launched+1,done_at-start_cycle+1);
        total+=done_at-start_cycle+1; total_load+=loaded-start_cycle+1;total_words+=count;
        limit=cycles+2000000;
        gpa=0;gpb=1;until_pins(2048);gpb=0;
      end
    end
    if(!bad_check) $display("GPIO_PASS tasks=%0d words=%0d load=%0d cycles=%0d",nlayers,total_words,total_load,total);
    $finish;
  end
  initial begin #180000000; $fatal(1,"boot timeout"); end
endmodule
