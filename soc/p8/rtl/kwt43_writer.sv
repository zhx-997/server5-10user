// SPDX-License-Identifier: MIT
// One page holds 99 rows of 16 signed F11 samples. Keep the row stable
// through backpressure and prefetch the next one during the first beat.
module kwt43_writer #(parameter PACK_LOW_FIRST=1)(
  input wire clk,rst_n,start,input wire [3:0] group_index,
  input wire [31:0] yb,
  output wire done,output reg [1:0] error,
  output wire mem_valid,output wire [31:0] addr,wdata,input wire mem_ready,
  input wire ret_valid,ret_err,output wire ret_ready,
  output wire y_read,output wire [6:0] y_addr,input wire [255:0] y_vector
);
  localparam IDLE=0, PRIME=1, CAPTURE=2, SEND=3, DRAIN=4, FINISH=5;
  reg [2:0] state, pair_id;
  reg [6:0] row;
  reg [31:0] base;
  reg [255:0] samples;
  reg pending;
  wire [31:0] pair_data=samples[32*pair_id+:32];
  assign addr=base+{16'b0,row,9'b0}+{27'b0,pair_id,2'b0};
  assign wdata=PACK_LOW_FIRST ? pair_data : {pair_data[15:0],pair_data[31:16]};
  assign mem_valid=rst_n && state==SEND;
  assign ret_ready=rst_n && pending;
  assign done=state==FINISH;
  wire accept=mem_valid && mem_ready;
  wire retire=ret_valid && ret_ready;
  // yram samples requests on the falling edge, independent of mem_ready.
  assign y_read=rst_n && (state==PRIME || (state==SEND && pair_id==0 && row<98));
  assign y_addr=state==PRIME ? 7'd0 : row+1'b1;

  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin
      state<=IDLE; pending<=0; error<=0; pair_id<=0; row<=0; base<=0;
    end else begin
      pending<=accept || (pending && !retire);
      if(retire && ret_err) begin
        error<=3;
        state<=accept ? DRAIN : FINISH;
      end else case(state)
        IDLE: if(start) begin
          base<=yb+{23'b0,group_index,5'b0};
          row<=0; pair_id<=0; error<=0; state<=PRIME;
        end
        PRIME: state<=CAPTURE;
        CAPTURE: state<=SEND;
        SEND: if(accept) begin
          pair_id<=pair_id+1'b1;
          if(pair_id==7) begin
            if(row==98) state<=DRAIN;
            else row<=row+1'b1;
          end
        end
        DRAIN: if(retire) state<=FINISH;
        FINISH: state<=IDLE;
        default: state<=IDLE;
      endcase
    end
  end
  always @(posedge clk)
    if(state==CAPTURE || (accept && pair_id==7 && row<98)) samples<=y_vector;
endmodule
