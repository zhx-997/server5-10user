// SPDX-License-Identifier: MIT
// The two halves of a row block arrive on consecutive clocks.
// Each group occupies exactly seven (F10) or eight (F11) 32-bit words.
module stream24_writer #(parameter BITS=14, ROWS=4)(
  input wire clk,rst_n,emit,upper,scrub,input wire [3:0] tile,group_id,
  input wire [ROWS*16*BITS-1:0] results,
  output reg valid,input wire ready,output wire [31:0] addr,data
);
  localparam WORDS=BITS/2;
  localparam FINAL_TILE=98/(2*ROWS), TAIL_ROWS=99-FINAL_TILE*2*ROWS;
  reg [ROWS*16*BITS-1:0] lower_rows,upper_rows;
  reg [$clog2(2*ROWS)-1:0] row;
  reg [2:0] word_idx;
  reg [31:0] row_base;
  reg tail;
  wire [ROWS*16*BITS-1:0] half=row>=ROWS?upper_rows:lower_rows;
  wire [$clog2(ROWS)-1:0] local_row=row>=ROWS?row-ROWS:row;
  wire [16*BITS-1:0] line=half[16*BITS*local_row+:16*BITS];
  assign data=line[32*word_idx+:32];
  assign addr=row_base+{27'd0,word_idx,2'b0};
  always @(posedge clk) begin
    if(scrub) begin lower_rows<=0;upper_rows<=0;end
    else if(emit && !upper) lower_rows<=results;
    else if(emit) upper_rows<=results;
  end
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin valid<=0;row<=0;word_idx<=0;tail<=0;row_base<=0;end
    else if(emit && (upper || (TAIL_ROWS<=ROWS && tile==FINAL_TILE))) begin
      valid<=1;row<=0;word_idx<=0;tail<=tile==FINAL_TILE;
      row_base<=32'ha0018000+(tile*(ROWS*32)+group_id)*(4*WORDS);
    end else if(valid && ready) begin
      if(word_idx==WORDS-1) begin
        word_idx<=0;
        row<=row+1'b1;
        row_base<=row_base+64*WORDS;
        if(row==(tail?TAIL_ROWS-1:2*ROWS-1)) valid<=0;
      end else word_idx<=word_idx+1'b1;
    end
  end
endmodule
