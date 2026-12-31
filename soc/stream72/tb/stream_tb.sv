`timescale 1ns/1fs
module stream_tb(output wire activity,output wire high_clock);
  reg hfclk=0,lfclk=0,external_reset_n=0,bootrom_n=1;
  wire clk,rst_n;
  always #3.333333333 hfclk=~hfclk;
  always #15258.7890625 lfclk=~lfclk;
  integer cycles=0;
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
  `define LINK dut.u_e203_subsys_top.u_e203_subsys_main.u_stream
  wire [31:0] ba=dut.sysmem_icb_cmd_addr;
  wire [31:0] bd=dut.sysmem_icb_cmd_wdata;
  wire fire=dut.sysmem_icb_cmd_valid&&dut.sysmem_icb_cmd_ready;
  wire [16:0] wi=ba[18:2];
  wire get=`LINK.active && `LINK.p_valid && `LINK.p_ready;
  wire rsp=dut.sysmem_icb_rsp_valid && dut.sysmem_icb_rsp_ready;
  localparam [31:0] X=32'ha0001000,W=32'ha0005000,B=32'ha0016000,Y=32'ha0018000,D=32'ha0000200;
`ifdef FC1_STREAM24
  localparam RESULT_WORDS=99*256*`FC1_BITS/32,MIN_PERIOD=3;
`else
  localparam RESULT_WORDS=12672,MIN_PERIOD=5;
`endif
  reg [31:0] firmware[0:4095],xx[0:4095],ww[0:16383],bb[0:255],yy[0:RESULT_WORDS-1];
  reg [31:0] frame[0:20736],dest[0:20735],signature,checks[0:31];
  integer ends[0:31],packets,x_packets;
  integer layer,mode,count,period,first,nlayers,start_cycle,loaded,launched,done_at;
  integer written=0,seen_y=0,greads=0,acks=0,reads=0,cleared=0,prev_get=0;
  integer total=0,total_load=0,total_words=0,limit=0;
  bit measure=0,y_pending=0,bad_check=0;
  assign activity=measure && done_at==0;
  assign high_clock=hfclk;
  integer read_at=0,response_count=0,accepted=0,issued=0;
`ifdef FC1_STREAM24
  integer x_end=0,first_mac=0,wfi_cycles=0,status_reads=0;
  integer busy_slots=0,last_start=0;
`endif
  integer sample_first=0,sample_count=1,bad_packet=0;
  bit batch=0;
  integer clear_x=1024,clear_w=256,clear_y=16384;
  integer previous_clear=0,uncleared=0,task_limit=0;
  integer fault_kind=0;
  bit fault_suite=0;
  wire expecting_error=bad_check || fault_kind!=0;
  wire [31:0] expected_status=fault_kind==6 ? 32'h80025000 :
                              (fault_kind==3 || fault_kind==4) ? 32'h80031000 : 32'h80023000;
  bit fresh[0:131071];
  string vec,fw,batch_dir;
  // Check physical addresses independently of the loader's skip logic.
  function automatic [31:0] erase_address(input integer position);
    integer j;
    begin
      j=position;
      if(j<4*clear_x) erase_address=X+4096*(j/clear_x)+4*(j%clear_x);
      else if(j<4*clear_x+64*clear_w) begin
        j=j-4*clear_x;
        erase_address=W+1024*(j/clear_w)+4*(j%clear_w);
      end else begin
        j=j-4*clear_x-64*clear_w;
        if(j<256) erase_address=B+4*j;
        else if(j<256+clear_y) erase_address=Y+4*(j-256);
        else erase_address=D+4*(j-256-clear_y);
      end
    end
  endfunction
  task automatic clear_bounds(input bit complete);
    begin
      clear_x=1024;clear_w=256;clear_y=16384;
`ifdef FC1_STREAM24
      if(complete) begin
        clear_x=0;clear_w=0;clear_y=RESULT_WORDS;
        for(integer j=0;j<4;j++) if(xx[j*1024]+9>clear_x) clear_x=xx[j*1024]+9;
        for(integer j=0;j<64;j++) if(ww[j*256]+2>clear_w) clear_w=ww[j*256]+2;
      end
`endif
    end
  endtask
  function automatic [31:0] stored(input integer i);
`ifdef FC1_MAPPED
    // Y begins at word 0x6000. Read the actual 1024-word macro arrays,
    // including the untouched tail in banks 36 through 39.
    case(i>>10)
      0: stored=dut.u_shared_sram.u_storage.\bank[24].ram .mem[i%1024];
      1: stored=dut.u_shared_sram.u_storage.\bank[25].ram .mem[i%1024];
      2: stored=dut.u_shared_sram.u_storage.\bank[26].ram .mem[i%1024];
      3: stored=dut.u_shared_sram.u_storage.\bank[27].ram .mem[i%1024];
      4: stored=dut.u_shared_sram.u_storage.\bank[28].ram .mem[i%1024];
      5: stored=dut.u_shared_sram.u_storage.\bank[29].ram .mem[i%1024];
      6: stored=dut.u_shared_sram.u_storage.\bank[30].ram .mem[i%1024];
      7: stored=dut.u_shared_sram.u_storage.\bank[31].ram .mem[i%1024];
      8: stored=dut.u_shared_sram.u_storage.\bank[32].ram .mem[i%1024];
      9: stored=dut.u_shared_sram.u_storage.\bank[33].ram .mem[i%1024];
      10: stored=dut.u_shared_sram.u_storage.\bank[34].ram .mem[i%1024];
      11: stored=dut.u_shared_sram.u_storage.\bank[35].ram .mem[i%1024];
      12: stored=dut.u_shared_sram.u_storage.\bank[36].ram .mem[i%1024];
      13: stored=dut.u_shared_sram.u_storage.\bank[37].ram .mem[i%1024];
      14: stored=dut.u_shared_sram.u_storage.\bank[38].ram .mem[i%1024];
      15: stored=dut.u_shared_sram.u_storage.\bank[39].ram .mem[i%1024];
      default: $fatal(1,"readback address");
    endcase
`else
    stored=dut.u_shared_sram.u_storage.mem[Y[18:2]+i];
`endif
  endfunction
  task automatic append_word(input [31:0] address,input [31:0] payload);
    dest[count]=address;
    frame[count]=payload;
    signature={signature[26:0],signature[31:27]}^payload;
    count=count+1;
  endtask
  task automatic make_frame;
    integer base,n,prior;
    begin
      $readmemh($sformatf("%s/layer%02d_x.hex",vec,layer),xx);
      $readmemh($sformatf("%s/layer%02d_w.hex",vec,layer),ww);
      $readmemh($sformatf("%s/layer%02d_b.hex",vec,layer),bb);
      $readmemh($sformatf("%s/layer%02d_y.hex",vec,layer),yy);
      // Corrupt one actual stream length, then recompute packet checks
      // normally. A transport check alone cannot detect truncation.
      if(fault_kind==3) xx[0]=1;
      if(fault_kind==4) ww[1024]=1;
      count=0; signature=32'h5163d924;
`ifdef FC1_STREAM24
      x_packets=0;
      for(integer s=0;s<16;s++)begin
        prior=count;
        for(integer j=0;j<4;j++)begin
          base=1024*j;n=xx[base]+9;
          if(n<10||n>1009)$fatal(1,"invalid X length");
          for(integer i=s*64;i<n && i<(s+1)*64;i++)
            append_word(X+4*(base+i),xx[base+i]);
        end
        if(count>prior)begin
          ends[x_packets]=count;
          checks[x_packets]=signature^((bad_check && s==bad_packet) ||
                                      (fault_kind==1 && s==0) || (fault_kind==2 && s==2));
          x_packets=x_packets+1;
          signature=32'h5163d924;
        end
      end
`else
      for(integer j=0;j<4;j++)begin
        base=1024*j;n=xx[base]+9;
        if(n<10||n>1024)$fatal(1,"invalid X length");
        for(integer i=0;i<n;i++)append_word(X+4*(base+i),xx[base+i]);
      end
      ends[0]=count; checks[0]=signature^bad_check;
      x_packets=1;
`endif
      packets=x_packets+16;
      if(bad_check && (bad_packet<0 || bad_packet>=x_packets)) $fatal(1,"invalid X packet");
      for(integer p=0;p<16;p++)begin
        signature=32'h5163d924;
        for(integer j=0;j<4;j++)begin
          base=256*(4*p+j);n=ww[base]+2;
          if(n<3||n>162)$fatal(1,"invalid W length");
          for(integer i=0;i<n;i++)append_word(W+4*(base+i),ww[base+i]);
        end
        for(integer i=16*p;i<16*p+16;i++)append_word(B+4*i,bb[i]);
        ends[p+x_packets]=count;checks[p+x_packets]=signature^(fault_kind==5 && p==8);
      end
    end
  endtask
  // 观察信号只用于独立计数和报错。发送端仅观察 GPIOB 引脚。
  always @(posedge clk) begin
    if(limit!=0 && cycles>limit)
      $fatal(1,"TIMEOUT pins=%h pc=%h addr=%h words=%0d clear=%0d",pins,`CPU.u_e203_core.u_e203_exu.u_e203_exu_commit.alu_cmt_i_pc,ba,written,cleared);
    if(rst_n && oe[31] && pins[31] && !expecting_error)
      $fatal(1,"CPU_ERROR status=%h words=%0d",pins,written);
    if(rst_n && rsp && dut.sysmem_icb_rsp_err) $fatal(1,"ICB error");
    if(rst_n && fire && !dut.sysmem_icb_cmd_read && !measure) begin
      if(bd!==0 || dut.sysmem_icb_cmd_wmask!==15) $fatal(1,"bad clear");
      if(ba!==erase_address(cleared))$fatal(1,"clear address %h expected=%h",ba,erase_address(cleared));
      if(fresh[wi])begin fresh[wi]=0;uncleared<=uncleared-1;end
      cleared<=cleared+1;
    end
    if(measure)begin
`ifdef FC1_STREAM24
      if(cycles>start_cycle+task_limit)
        $fatal(1,"task timeout layer=%0d reads=%0d writes=%0d pins=%h",layer,reads,seen_y,pins);
      if(done_at==0) begin
        if(`LINK.c_valid && `LINK.c_ready && `LINK.c_read && `LINK.c_addr==32'ha0080000)
          status_reads<=status_reads+1;
`ifndef FC1_MAPPED
        if(dut.u_e203_subsys_top.u_e203_subsys_main.core_wfi) wfi_cycles<=wfi_cycles+1;
        if(`LINK.accel.datapath.launch && first_mac==0) first_mac<=cycles;
`endif
        if(fire) busy_slots<=busy_slots+(dut.sysmem_icb_cmd_read?2:1);
      end
`endif
      if(`LINK.launch)begin
        if(`LINK.c_data[1:0]!=2 || `LINK.c_data[11:8]!=layer || launched!=0)
          $fatal(1,"CPU command %h",`LINK.c_data);
        launched<=cycles;
      end
      if(`LINK.active && `LINK.m_valid && `LINK.m_ready)issued<=issued+1;
      if(rsp)begin
        if(response_count==accepted && (!fire || dut.sysmem_icb_cmd_read))
          $fatal(1,"response without a matching operation");
        response_count<=response_count+1;
        if(y_pending)begin done_at<=cycles; y_pending<=0;end
      end
      if(get)begin
        if(`LINK.p_addr==32'h10012004 && `LINK.p_read)begin
          if(greads<6 && layer==first) $display("GET index=%0d cycle=%0d delta=%0d",greads,cycles,cycles-prev_get);
          greads<=greads+1;prev_get<=cycles;
        end else if(`LINK.p_addr==32'h10040008 && !`LINK.p_read)acks<=acks+1;
        else $fatal(1,"unexpected peripheral access");
      end
      if(fire)begin
        accepted<=accepted+1;
        if(ba[31:19]!==13'h1400||ba[1:0]!==0)$fatal(1,"unaligned or invalid");
        if(dut.sysmem_icb_cmd_read)begin
          if(!fresh[wi])$fatal(1,"stale read %h",ba);
          if(reads==0) read_at<=cycles;
          reads<=reads+1;
        end else begin
          if(dut.sysmem_icb_cmd_wmask!==15 || fresh[wi])$fatal(1,"duplicate/partial %h",ba);
          fresh[wi]=1;
          uncleared<=uncleared+1;
          if(ba>=Y)begin
            if(ba>=Y+4*RESULT_WORDS || bd!==yy[(ba-Y)>>2])
              $fatal(1,"bad result %h data=%h expected=%h",ba,bd,yy[(ba-Y)>>2]);
            seen_y<=seen_y+1;
            if(seen_y==RESULT_WORDS-1)begin
              if(accepted!=2*count+RESULT_WORDS-1) $fatal(1,"unexpected final write position");
              if(rsp && response_count==accepted) done_at<=cycles;
              else y_pending<=1;
            end
          end else if(ba>=X)begin
            if(written>=count || ba!==dest[written] || bd!==frame[written])
              $fatal(1,"LOAD index=%0d got=%h:%h expected=%h:%h gap=%0d",written,ba,bd,dest[written],frame[written],cycles-prev_get);
            written<=written+1;
`ifdef FC1_STREAM24
            if(written==ends[x_packets-1]-1) x_end<=cycles;
`endif
            if(written==count-1)loaded<=cycles;
          end else $fatal(1,"unexpected write %h",ba);
        end
      end
    end
  end
  task automatic until_pins(input [31:0] value);
    while((pins & oe)!==value) @(negedge clk);
  endtask
  task automatic send_frame;
    bit ack;
    integer offset;
    begin : transmit
      ack=0; gpa=(fault_kind==6?12:layer)+(period<<8); gpb=1+2*mode;
      until_pins(256);
      if(fault_kind==6) begin
        repeat(40) begin
          @(negedge clk);
          if((pins&oe)!==256) $fatal(1,"request acknowledged its own error");
        end
        gpb=0;
        disable transmit;
      end
      gpb=0;offset=0;
      for(integer p=0;p<(bad_check?bad_packet+1:packets);p++)begin
        gpa=frame[offset];
        for(integer i=offset;i<ends[p];i++)begin
          if(i==offset || !mode[1])begin
            ack=!ack;
            while(pins[4]!==ack && !pins[31]) @(negedge clk);
          end else repeat(period)@(negedge clk);
          if(pins[31]) disable transmit;
          gpa=(i==ends[p]-1)?checks[p]:frame[i+1];
        end
        if(p!=packets-1 && (!bad_check || p<bad_packet))begin
          ack=!ack;
          while(pins[4]!==ack && !pins[31]) @(negedge clk);
          if(pins[31]) disable transmit;
        end
        offset=ends[p];
      end
    end
  endtask
  initial begin
    if(!$value$plusargs("VEC=%s",vec)||!$value$plusargs("FW=%s",fw)||
       !$value$plusargs("MODE=%d",mode)||!$value$plusargs("PERIOD=%d",period)||
       !$value$plusargs("FIRST=%d",first)||!$value$plusargs("LAYERS=%d",nlayers))$fatal(1,"arguments");
    if(mode<0||mode>3||period<MIN_PERIOD||period>255||first<0||nlayers<1||first+nlayers>12)$fatal(1,"configuration");
    bad_check=$test$plusargs("BAD_CHECK");
`ifdef FC1_STREAM24
    if($value$plusargs("BAD_PACKET=%d",bad_packet)) bad_check=1;
    fault_suite=$test$plusargs("FAULT_SUITE");
    if(fault_suite && (bad_check || nlayers!=1 || !mode[1])) $fatal(1,"fault suite arguments");
    batch=$value$plusargs("SAMPLE_FIRST=%d",sample_first);
    if(batch) begin
      if(!$value$plusargs("SAMPLE_COUNT=%d",sample_count) || sample_first<0 ||
         sample_count<1 || sample_count>16 || sample_first+sample_count>600 ||
         first!=0 || nlayers!=12 || bad_check || !mode[1] || fault_suite) $fatal(1,"invalid sample range");
      batch_dir=vec;
    end
`endif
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
    for(integer sample_id=sample_first;sample_id<sample_first+sample_count;sample_id++)begin
    if(batch) begin
      vec=$sformatf("%s/sample%03d",batch_dir,sample_id);
      $display("SAMPLE_BEGIN id=%0d",sample_id);
    end
    total=0;total_load=0;total_words=0;
    for(layer=first;layer<first+nlayers;layer++)begin
    for(integer attempt=0;attempt<=(fault_suite?6:0);attempt++)begin
      fault_kind=fault_suite && attempt<6 ? attempt+1 : 0;
      make_frame();
      until_pins(32);
      if(cleared!=4*clear_x+64*clear_w+256+clear_y+8 || uncleared!=0)
        $fatal(1,"CLEAR count=%0d remaining=%0d",cleared,uncleared);
      previous_clear=cleared;
      cleared=0; written=0; seen_y=0; greads=0; acks=0; reads=0;
      accepted=0;issued=0;response_count=0;read_at=0;
      loaded=0;launched=0;done_at=0;
      task_limit=180000+(count+packets)*period;
      limit=cycles+task_limit+2000000;
      start_cycle=cycles;measure=1;
`ifdef FC1_STREAM24
      x_end=0;first_mac=0;wfi_cycles=0;status_reads=0;busy_slots=0;
`endif
      send_frame();
      if(expecting_error) begin
        while(!pins[31]) begin
          if(pins[10]) $fatal(1,"invalid task accepted");
          @(negedge clk);
        end
        if((pins&oe)!==expected_status || issued!=accepted || accepted!=response_count || done_at!=0)
          $fatal(1,"error response %h issued=%0d accepted=%0d replied=%0d",pins,issued,accepted,response_count);
        if(fault_kind<=3 && seen_y!=0) $fatal(1,"result from invalid X");
        if(fault_kind==5 && (seen_y==0 || seen_y>=RESULT_WORDS)) $fatal(1,"late packet coverage");
        if(fault_kind==6 && (launched!=0 || accepted!=0 || seen_y!=0)) $fatal(1,"invalid layer issued");
        if(bad_check) begin
          if(written!=ends[bad_packet] || ((bad_packet==0 || !mode[0]) && reads!=0) ||
             (mode[0] && bad_packet>0 && (reads==0 || reads>ends[bad_packet-1])))
            $fatal(1,"accepted corrupt frame");
          $display("BAD_CHECK_REJECTED");$finish;
        end
        $display("REJECTED kind=%0d status=%h replies=%0d partial=%0d",fault_kind,pins,accepted,seen_y);
        measure=0;
        clear_bounds(0);
        gpa=0;gpb=1;until_pins(2048);gpb=0;
      end else begin
        until_pins(1024);
        measure=0;
`ifdef FC1_STREAM24
        if(!x_end || (mode[0] && x_packets>1 && read_at>=x_end) ||
           (!mode[0] && read_at<=x_end) || busy_slots!=3*count+RESULT_WORDS)
          $fatal(1,"invalid X release or SRAM occupancy");
`ifndef FC1_MAPPED
        if(first_mac<=read_at) $fatal(1,"array did not start");
`ifdef FC1_WAIT_IRQ
        if(wfi_cycles<done_at-start_cycle-250 || status_reads!=0)
          $fatal(1,"WFI coverage cycles=%0d reads=%0d",wfi_cycles,status_reads);
`endif
`endif
        $display("STREAM24 layer=%0d x_end=%0d stripes=%0d first_mac=%0d wfi=%0d polls=%0d occupancy=%0d start_gap=%0d wipe=%0d",
          layer,x_end-start_cycle+1,x_packets,first_mac?first_mac-start_cycle+1:0,wfi_cycles,status_reads,
          busy_slots,last_start?start_cycle-last_start:0,previous_clear);
        last_start=start_cycle;
`endif
        if(written!=count||greads!=count+packets||acks!=(mode[1]?2*packets-1:count+packets-1)||
           reads!=count||issued!=accepted||accepted!=response_count||accepted!=count*2+RESULT_WORDS||
           seen_y!=RESULT_WORDS||y_pending||launched<=start_cycle||done_at<=loaded||
`ifdef FC1_STREAM24
           read_at>=loaded)
`else
           (mode[0]?(read_at>=loaded):(read_at<=loaded)))
`endif
           $fatal(1,"coverage %0d %0d %0d %0d %0d %0d %0d",written,greads,acks,seen_y,loaded,launched,done_at);
        for(integer i=0;i<16384;i++)begin
          if(i<RESULT_WORDS)begin
            if(stored(i)!==yy[i])$fatal(1,"stored Y %0d",i);
          end else if(stored(i)!==0)$fatal(1,"guard");
        end
        $display("STREAM_TASK layer=%0d mode=%0d rows=%0d period=%0d words=%0d acks=%0d reads=%0d writes=%0d dispatch=%0d first_read=%0d load_end=%0d cycles=%0d",layer,mode,`FC1_ROWS,period,count,acks,reads,seen_y,launched-start_cycle+1,read_at-start_cycle+1,loaded-start_cycle+1,done_at-start_cycle+1);
        total+=done_at-start_cycle+1; total_load+=loaded-start_cycle+1;total_words+=count;
        clear_bounds(1);
        limit=cycles+2000000;
        gpa=0;gpb=1;until_pins(2048);gpb=0;
      end
    end
    end
    if(!bad_check) $display("STREAM_PASS tasks=%0d words=%0d load=%0d cycles=%0d",nlayers,total_words,total_load,total);
    $fflush();
    end
    $finish;
  end
  initial begin #180000000; if(limit==0) $fatal(1,"boot timeout"); end
endmodule
