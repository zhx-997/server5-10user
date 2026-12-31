// SPDX-License-Identifier: MIT
// PPI reads the original GPIOA input register. GPIOB[4] acknowledges
// samples. Each packet ends in a check word; release follows write replies.
module fc1_loader(
  input wire clk,rst_n,start,clear,abort_run,fast,input wire [7:0] period,
  output wire p_valid,p_read,input wire p_ready,
  output wire [31:0] p_addr,p_data,input wire p_rsp,p_err,input wire [31:0] p_rdata,
  output wire valid,output wire [31:0] addr,data,input wire ready,input wire ack,
  output wire scrub,output wire [9:0] scrub_addr,
`ifdef FC1_STREAM24
  output reg [4:0] released,input wire bounded_clear,
`endif
  output reg x_done,output reg [4:0] panels,output wire done,idle,output reg [7:0] fault
);
  localparam WAIT_CMD=0,ZERO=1,ZERO_END=2,GET=3,VALUE=4,SIGNAL=5,SIG_END=6,
             BARRIER=7,FINISHED=8,FAILED=9;
  localparam [31:0] X=32'ha0001000,W=32'ha0005000,B=32'ha0016000,
                    Y=32'ha0018000,D=32'ha0000200,SEED=32'h5163d924;
  reg [3:0] state;
  reg [15:0] index;
  reg [2:0] part;
  reg [10:0] offset,last;
  reg [31:0] checksum;
  reg first_word,check_word,phase;
  reg [7:0] delay_count;
  reg [3:0] inflight;
  reg pending;
  reg [31:0] write_addr,write_data;
  wire bias=part==4;
  wire bad_length=!bias && offset==0 && (p_rdata==0 || p_rdata>(x_done?160:1000));
  wire end_param=bias ? offset==15 : offset!=0 && offset==last;
`ifdef FC1_STREAM24
  // X keeps its original four address ranges. One checked packet covers
  // up to 64 words from each nonempty stream, in ascending stream order.
  reg [9:0] x_last[0:3];
  wire [3:0] following, next_mask;
  for(genvar j=0;j<4;j=j+1) begin : live
    if(j==0) assign following[j]=1'b0;
    else assign following[j]=j>part && (released==0 || {1'b0,x_last[j][9:6]}>=released);
    assign next_mask[j]={1'b0,x_last[j][9:6]}>released;
  end
  function automatic [1:0] lowest(input [3:0] lanes);
    lowest=lanes[0]?0:lanes[1]?1:lanes[2]?2:3;
  endfunction
  wire end_x=offset[5:0]==63 || (offset!=0 && offset==x_last[part[1:0]]);
  wire end_block=x_done ? end_param : end_x;
  wire end_packet=x_done ? bias && end_param : end_x && following==0;
  // The next beat is always present after a non-initial data word:
  // at the end of a packet it is the check word. Never read ahead
  // across a signal, packet boundary or an unacknowledged first word.
  reg [1:0] p_count;
  reg hold_read;
  wire can_renew=state==VALUE && fast && !first_word && !check_word &&
                 delay_count==0 && !abort_run && p_count==1;
  wire renew=hold_read || (can_renew && ((!p_rsp && period==3) ||
             (p_rsp && !p_err && (!pending || ready) && !bad_length)));
  wire next_inflight=p_count==2 || (renew && p_ready);
  wire peripheral_idle=p_count==0 && !hold_read;
  // A successful transfer can only write offsets 0..last in the X and W
  // ranges. Erase all lanes up to the maximum including their headers.
  reg [9:0] x_high;
  reg [7:0] w_high;
  reg [10:0] scrub_count;
  localparam Y_LAST=20736+99*256*`FC1_BITS/32-1;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin x_high<=0;w_high<=0;scrub_count<=0;end
    else if(start) begin
      scrub_count<=0;
      if(!clear) begin x_high<=0;w_high<=0;end
    end else if(scrub) scrub_count<=scrub_count+1'b1;
    else if(state==VALUE && p_rsp && !p_err && !check_word && !bad_length && !bias && offset==0) begin
      if(!x_done && p_rdata[9:0]+10'd8>x_high) x_high<=p_rdata[9:0]+10'd8;
      if(x_done && p_rdata[7:0]+8'd1>w_high) w_high<=p_rdata[7:0]+8'd1;
    end
  end
  wire [15:0] next_index=!bounded_clear ? index+16'd1 :
       index<4096 && index[9:0]==x_high ? {index[15:10]+6'd1,10'b0} :
       index>=4096 && index<20480 && index[7:0]==w_high ? {index[15:8]+8'd1,8'b0} :
       index==Y_LAST ? 16'd37120 : index+16'd1;
  always @(posedge clk)
    if(state==VALUE && p_rsp && !check_word && !x_done && offset==0)
      x_last[part[1:0]]<=p_rdata[9:0]+10'd8;
`else
  wire end_block=end_param;
  wire end_packet=x_done ? bias && end_block : part==3 && end_block;
  wire renew=1'b0;
  wire next_inflight=1'b0;
  wire peripheral_idle=1'b1;
  wire [15:0] next_index=index+16'd1;
`endif
  wire [31:0] dest=!x_done ? X+{18'b0,part[1:0],offset[9:0],2'b0} :
       bias ? B+{22'b0,panels[3:0],offset[3:0],2'b0} :
              W+{16'b0,panels[3:0],part[1:0],offset[7:0],2'b0};
  wire [31:0] zero_addr=index<20480 ? X+{14'b0,index,2'b0} :
       index<20736 ? B+{22'b0,index[7:0],2'b0} :
       index<37120 ? Y+((index-32'd20736)<<2) : D+{27'b0,index[2:0],2'b0};
`ifdef FC1_STREAM24
  assign scrub=state==ZERO && !scrub_count[10] && ready;
  assign scrub_addr=scrub_count[9:0];
`else
  assign scrub=state==ZERO && index<1024 && ready;
  assign scrub_addr=index[9:0];
`endif
  // In paced mode the PPI can fetch while the preceding SRAM store waits.
  // A missed deadline or a full holding register rejects the task.
  assign p_valid=(state==GET && (fast || !pending) && delay_count==0) || state==SIGNAL || renew;
  assign p_read=state==GET || renew;
  assign p_addr=p_read?32'h10012004:32'h10040008;
  assign p_data=32'h20|{27'b0,!phase,4'b0};
  assign valid=state==ZERO || pending;
  assign addr=state==ZERO?zero_addr:write_addr;
  assign data=state==ZERO?32'b0:write_data;
  assign done=state==FINISHED;
  assign idle=(state==WAIT_CMD || state==FINISHED || state==FAILED) && !pending && inflight==0 && peripheral_idle;
  wire take=valid && ready;
  wire p_fire=p_valid && p_ready;
  wire drained=inflight==0 && !pending;
`ifdef FC1_STREAM24
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin p_count<=0;hold_read<=0;end
    else begin
      if(p_fire!=p_rsp) p_count<=p_fire?p_count+1'b1:p_count-1'b1;
      hold_read<=renew && !p_ready;
    end
  end
`endif

  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin
      state<=WAIT_CMD; index<=0; phase<=0; part<=0; offset<=0; last<=0;
      checksum<=SEED; first_word<=1; check_word<=0; x_done<=0; panels<=0;
      delay_count<=0; pending<=0; inflight<=0; fault<=0;
`ifdef FC1_STREAM24
      released<=0;
`endif
    end else begin
      if(take) pending<=0;
      if(take!=ack) inflight<=take?inflight+1'b1:inflight-1'b1;
      if(delay_count!=0) delay_count<=delay_count-1'b1;
      if(start) begin
        state<=clear?ZERO:GET; index<=0; phase<=0; part<=0; offset<=0; last<=0;
        checksum<=SEED; first_word<=1; check_word<=0; x_done<=0; panels<=0;
        delay_count<=0; fault<=0;
`ifdef FC1_STREAM24
        released<=0;
`endif
      end else if(p_rsp && p_err) begin state<=FAILED; fault<=8'h21; end
      else if(abort_run && !p_valid && state!=VALUE && state!=SIG_END) begin
        state<=FAILED; pending<=0;
      end else case(state)
        ZERO: if(take) begin
          index<=next_index;
          if(index==37127) state<=ZERO_END;
        end
        ZERO_END: if(drained) state<=FINISHED;
        GET: begin
          if(fast && p_valid && !p_ready) fault<=8'h28;
          if(p_fire) begin
            state<=VALUE;
            if(fast) delay_count<=period-1'b1;
          end
        end
        VALUE: if(!p_rsp) begin
          if(renew && p_ready) delay_count<=period-1'b1;
          else if(fast && !first_word && !check_word && delay_count==0) fault<=8'h28;
        end else begin
          if(abort_run) state<=FAILED;
          else if(fast && !check_word && pending && !ready) begin state<=FAILED; fault<=8'h28; end
          else if(fast && !first_word && !check_word && delay_count==0 && !renew && !bad_length) begin state<=FAILED; fault<=8'h28; end
          else if(check_word) begin
            if(checksum!=p_rdata) begin state<=FAILED; fault<=8'h23; end
            else state<=BARRIER;
          end else if(bad_length) begin state<=FAILED; fault<=8'h22; end
          else begin
            pending<=1;
            checksum<={checksum[26:0],checksum[31:27]}^p_rdata;
            if(offset==0) last<=p_rdata[10:0]+(x_done?11'd1:11'd8);
            if(end_block) begin
`ifdef FC1_STREAM24
              if(!x_done) begin
                offset<={1'b0,released[3:0],6'b0};
                part<={1'b0,lowest(following)};
              end else
`endif
              begin offset<=0; part<=end_packet?0:part+1'b1; end
            end
            else offset<=offset+1'b1;
            if(end_packet) check_word<=1;
            state<=(!fast || first_word)?SIGNAL:next_inflight?VALUE:GET;
            if(renew && p_ready) delay_count<=period-1'b1;
            if(renew && !p_ready) fault<=8'h28;
            first_word<=0;
          end
        end
        SIGNAL: if(p_fire) begin state<=SIG_END; phase<=!phase; end
        SIG_END: if(p_rsp) begin state<=abort_run?FAILED:GET; delay_count<=fast?0:2; end
        BARRIER: if(drained) begin
          if(x_done) panels<=panels+1'b1;
`ifdef FC1_STREAM24
          if(!x_done) begin
            released<=released+1'b1;
            x_done<=next_mask==0;
            part<=next_mask==0?0:{1'b0,lowest(next_mask)};
            offset<=next_mask==0?0:{released+5'd1,6'b0};
          end
`else
          x_done<=1;
`endif
          checksum<=SEED; first_word<=1; check_word<=0;
          state<=(x_done && panels==15)?FINISHED:SIGNAL;
        end
        WAIT_CMD,FINISHED,FAILED: ;
        default: begin state<=FAILED; fault<=8'h24; end
      endcase
    end
  end
  always @(posedge clk) if(state==VALUE && p_rsp && !check_word && (!pending || ready)) begin
    write_addr<=dest; write_data<=p_rdata;
  end
`ifndef SYNTHESIS
  always @(posedge clk) if(rst_n) begin
    if(ack && inflight==0) $fatal(1,"orphan loader response");
    if(start && !idle) $fatal(1,"loader still active");
`ifdef FC1_STREAM24
    if(p_rsp && p_count==0) $fatal(1,"orphan peripheral reply");
    if(p_count>2) $fatal(1,"peripheral request queue full");
    if(state==ZERO_END && scrub_count!=1024) $fatal(1,"incomplete private memory clear");
`else
    if(p_rsp && state!=VALUE && state!=SIG_END) $fatal(1,"orphan peripheral reply");
`endif
  end
`endif
endmodule
