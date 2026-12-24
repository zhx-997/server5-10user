`timescale 1ns/1ps
// 加速器与真实装载任务联合仿真。单口同步存储，测试平台代发 NICE 指令。
// 每层清空已写标志，核查每个地址、写响应以及所有 Y 槽的尾部保护字。
module tb_streamed_matrix;
    localparam [31:0] BASE=32'ha0000000,XBASE=BASE+'h1000,WBASE=BASE+'h5000,
                      BBASE=BASE+'h16000,YBASE=BASE+'h18000,DESC=BASE+'h200;
    reg clk=0,rst_n=0;
    always #3.333333 clk=~clk;
    reg [31:0] memory[0:131071],xwords[0:4095],wwords[0:16383],bias[0:255],expected[0:16383];
    reg [31:0] scales[0:11],reads[0:11],writes[0:11];
    reg loaded[0:131071];
    reg [15:0] groups[0:63];
    reg req=0,load=0,ack=0,rsp=0;
    reg [31:0] la=0,ld=0,rd=0;
    wire ready,complete,fault,valid,reading,consume,blocked;
    wire [31:0] result,addr,wd;
    wire [1:0] size;
    wire grant=!blocked && !load;
    wire fire=valid && grant;
    integer count_r=0,count_w=0,stalls=0,checked=0,layer;
    integer first_r,first_w,cycles=0,start_cycle=0;
    integer cyc_x=0,cyc_first=0,cyc_next=0,cyc_prev=0,cyc_join=0,cyc_last=0,cyc_done=0;
    integer cyc_first_start=0,cyc_done_valid=0;
    string vector_dir;
    integer max_layers=12;
    kwt_panel_release rel(.clk(clk),.rst_n(rst_n),.load_fire(load),.load_read(1'b0),
        .load_addr(la),.load_data(ld),.load_mask(4'hf),.ack(ack),.err(1'b0),
        .read_request(reading),.address(addr),.blocked(blocked));
    kwt_nice_core #(.MEM_BASE(BASE),.MEM_BYTES(524288)) dut(
        .nice_clk(clk),.nice_rst_n(rst_n),.nice_req_valid(req),.nice_req_ready(ready),
        .nice_req_inst(32'h8000607b),.nice_req_rs1(DESC),.nice_req_rs2(32'd0),
        .nice_rsp_valid(complete),.nice_rsp_ready(1'b1),.nice_rsp_rdat(result),.nice_rsp_err(fault),
        .nice_icb_cmd_valid(valid),.nice_icb_cmd_ready(grant),.nice_icb_cmd_addr(addr),
        .nice_icb_cmd_read(reading),.nice_icb_cmd_wdata(wd),.nice_icb_cmd_size(size),
        .nice_icb_rsp_valid(rsp),.nice_icb_rsp_ready(consume),.nice_icb_rsp_err(1'b0),
        .nice_icb_rsp_rdata(rd));
    always @(posedge clk)begin
        cycles<=cycles+1;
        if(rst_n)begin
            if(dut.core.state==4'd2)cyc_x=cyc_x+1;
            if(dut.core.state==4'd4)cyc_first=cyc_first+1;
            if(dut.core.state==4'd7||dut.core.state==4'd8)cyc_next=cyc_next+1;
            if(dut.core.state==4'd9||dut.core.state==4'd10)cyc_prev=cyc_prev+1;
            if(dut.core.state==4'd11)cyc_join=cyc_join+1;
            if(dut.core.state==4'd12||dut.core.state==4'd13)cyc_last=cyc_last+1;
            if(dut.core.state==4'd14)cyc_done=cyc_done+1;
            if(dut.core.state==4'd6 && dut.core.group_n==0 && !dut.core.done_valid)cyc_first_start=cyc_first_start+1;
        end
        if(cycles-start_cycle>200000)
            $fatal(1,"STALLED layer=%0d addr=%h valid=%b blocked=%b reads=%0d writes=%0d",layer,addr,valid,blocked,count_r,count_w);
        ack<=load;
        rsp<=fire;
        if(rsp && !consume)$fatal(1,"RSP_STALL");
        if(valid && blocked)stalls<=stalls+1;
        if(load)begin
            memory[la[18:2]]<=ld;
            loaded[la[18:2]]<=1;
        end
        if(fire)begin
            if(addr[31:19]!==BASE[31:19] || addr[1:0]!==0 || size!==2)$fatal(1,"ADDRESS");
            if(reading)begin
                if(loaded[addr[18:2]]!==1)$fatal(1,"READ_BEFORE_WRITE %h",addr);
                rd<=memory[addr[18:2]];
                count_r<=count_r+1;
            end else begin
                if(addr<YBASE || addr>=YBASE+65536 || loaded[addr[18:2]])$fatal(1,"WRITE %h",addr);
                memory[addr[18:2]]<=wd;
                loaded[addr[18:2]]<=1;
                count_w<=count_w+1;
            end
        end
    end
    task automatic store_word(input [31:0] a,d);
        begin
            @(negedge clk);la=a;ld=d;load=1;
            @(negedge clk);load=0;
            @(negedge clk);
            if(a==BASE)begin
                if(!ready)$fatal(1,"NICE_BUSY");
                req=1;@(negedge clk);req=0;
                // 强制第一组等到计算核到达权重窗口，检查反压与恢复。
                if(layer==0)wait(valid && blocked);
            end
        end
    endtask
    `include "panel_load.svh"
    initial begin
        if(!$value$plusargs("VEC_DIR=%s",vector_dir))$fatal(1,"VEC_DIR");
        if($value$plusargs("MAX_LAYERS=%d",max_layers))begin end
        $readmemh({vector_dir,"/params.hex"},scales);
        $readmemh({vector_dir,"/reads.hex"},reads);
        $readmemh({vector_dir,"/writes.hex"},writes);
        repeat(4)@(negedge clk);rst_n=1;
        for(layer=0;layer<max_layers;layer=layer+1)begin
            $readmemh($sformatf("%s/layer%02d_x.hex",vector_dir,layer),xwords);
            $readmemh($sformatf("%s/layer%02d_w.hex",vector_dir,layer),wwords);
            $readmemh($sformatf("%s/layer%02d_b.hex",vector_dir,layer),bias);
            $readmemh($sformatf("%s/layer%02d_wire.hex",vector_dir,layer),expected);
            $readmemh($sformatf("%s/layer%02d_groups.hex",vector_dir,layer),groups);
            for(integer j=0;j<131072;j=j+1)loaded[j]=0;
            for(integer j=0;j<16384;j=j+1)memory[24576+j]=32'h5a5aa5a5;
            first_r=count_r;first_w=count_w;start_cycle=cycles;
            $display("BEGIN layer=%0d",layer);$fflush();
            store_word(DESC,32'h3154574b);store_word(DESC+4,32'h00010004);
            store_word(DESC+8,layer);store_word(DESC+12,XBASE);store_word(DESC+16,WBASE);
            store_word(DESC+20,BBASE);store_word(DESC+24,YBASE);store_word(DESC+28,scales[layer]);
            load_streamed_task(layer);
            wait(complete);
            @(negedge clk);
            if({fault,result}!==33'd0 || rsp || valid || (count_r-first_r)!==reads[layer] || (count_w-first_w)!==writes[layer])
                $fatal(1,"TASK %0d %h reads=%0d writes=%0d",layer,result,count_r,count_w);
            for(integer j=0;j<16384;j=j+1)begin
                if(loaded[24576+j]!==((j%256)<groups[j/256]) || memory[24576+j]!==expected[j])
                    $fatal(1,"OUTPUT layer=%0d word=%0d",layer,j);
            end
            checked=checked+count_w-first_w;
            $display("MATRIX layer=%0d reads=%0d writes=%0d",layer,count_r-first_r,count_w-first_w);
            $display("PROFILE layer=%0d cycles=%0d core_cycles=%0d x_start=%0d first_start=%0d next=%0d prev=%0d join=%0d last=%0d done=%0d",layer,cycles-start_cycle,dut.core.core_cycles,cyc_x,cyc_first,cyc_next,cyc_prev,cyc_join,cyc_last,cyc_done);
            $fflush();
            @(negedge clk);
        end
        if(max_layers==12 && (stalls==0 || checked!=58547))$fatal(1,"MATRIX_COVERAGE %0d %0d",stalls,checked);
        $display("STREAM_MATRIX_PASS layers=%0d words=%0d blocked_cycles=%0d",max_layers,checked,stalls);
        $finish;
    end
    initial begin #30000000;$fatal(1,"MATRIX_TIMEOUT");end
endmodule
