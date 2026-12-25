// SPDX-License-Identifier: MIT
// 只使用现有 NICE 主接口。一次搬运依次读取 GPIOA、按需应答 GPIOB、写共享 SRAM。
// op 是下一条请求。单笔在途的主接口仅在前一笔成功返回时接收后继请求。
module gpio72_dma(
  input wire clk,rst_n,start,input wire [6:0] command,
  output wire req_valid,input wire req_ready,output reg [31:0] addr,data,
  output wire rd,input wire ret_valid,ret_err,input wire [31:0] rdata,
  output wire done,output reg [31:0] status,
  output wire scrub,output wire [9:0] scrub_addr
);
  localparam IDLE=0, ZERO=1, GET=2, ACK=3, PUT=4, CHECK=5, DRAIN=6, FINISH=7;
  localparam [31:0] X=32'ha0001000, W=32'ha0005000, B=32'ha0016000,
                    Y=32'ha0018000, DESC=32'ha0000200;
  reg [2:0] op;
  reg [15:0] index;
  reg [6:0] slot;
  reg [10:0] offset,last;
  reg burst,stream,full,phase,after_ack,clearing;
  reg [31:0] sample,signature;
  wire [31:0] word_in=after_ack ? sample : rdata;
  wire x=slot<4, b=slot==68;
  wire ack_this=stream ? index==0 : (!burst || index[4:0]==0);
  wire bad_length=!full && !b && offset==0 &&
                  (word_in==0 || word_in>(x ? 32'd1000 : 32'd160));
  wire end_slot=full ? (offset==(x ? 1023 : 255)) :
                       (b ? offset==255 : offset!=0 && offset==last);
  assign scrub=op==ZERO && index<1024;
  assign scrub_addr=index[9:0];
  assign rd=op==GET || op==CHECK;
  assign req_valid=op==ZERO || op==GET || op==ACK || op==CHECK ||
                   (op==PUT && !bad_length);
  assign done=op==FINISH;
  always @* begin
    data=0;
    addr=32'h10012004;
    case(op)
      ZERO: begin
        if(index<20480) addr=X+{14'd0,index,2'd0};
        else if(index<20736) addr=B+{22'd0,index[7:0],2'd0};
        else if(index<37120) addr=Y+((index-32'd20736)<<2);
        else addr=DESC+{27'd0,index[2:0],2'd0};
      end
      ACK: begin addr=32'h10040008; data=32'h20|{27'd0,~phase,4'd0}; end
      PUT: begin
        data=word_in;
        if(x) addr=X+{18'd0,slot[1:0],offset[9:0],2'd0};
        else if(b) addr=B+{22'd0,offset[7:0],2'd0};
        else addr=W+{16'd0,slot[5:0]-6'd4,offset[7:0],2'd0};
      end
      default: begin end
    endcase
  end
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin
      op<=IDLE; index<=0; slot<=0; offset<=0; last<=0; phase<=0;
      stream<=0; burst<=0; full<=0; after_ack<=0; signature<=0; status<=0; clearing<=0; sample<=0;
    end else if(ret_valid && ret_err) begin
      status<=32'h21; op<=FINISH;
    end else case(op)
      IDLE: if(start) begin
        op<=command==7'h41 ? ZERO : GET;
        clearing<=command==7'h41;
        stream<=command==7'h45;
        burst<=command==7'h43;
        full<=command==7'h44;
        status<=0; index<=0; phase<=0; offset<=0; last<=0; slot<=0;
        signature<=32'h5163d924;
      end
      ZERO: if(req_ready) begin
        index<=index+1'b1;
        if(index==37127) op<=DRAIN;
      end
      GET: if(req_ready) begin
        op<=ack_this ? ACK : PUT;
        after_ack<=ack_this;
      end
      ACK: if(req_ready) begin
        sample<=rdata; phase<=~phase; op<=PUT;
      end
      PUT: if(req_ready) begin
        if(bad_length) begin status<=32'h22; op<=FINISH; end
        else begin
          signature<={signature[26:0],signature[31:27]}^word_in;
          index<=index+1'b1;
          if(offset==0) last<=word_in[10:0]+(x ? 11'd8 : 11'd1);
          if(end_slot) begin offset<=0; slot<=slot+1'b1; end
          else offset<=offset+1'b1;
          op<=end_slot && b ? CHECK : GET;
        end
      end
      CHECK: if(req_ready) op<=DRAIN;
      DRAIN: if(ret_valid) begin
        if(!clearing && rdata!=signature) status<=32'h23;
        op<=FINISH;
      end
      FINISH: op<=IDLE;
      default: begin status<=32'h24; op<=FINISH; end
    endcase
  end
endmodule
