// SPDX-License-Identifier: MIT
// Two rows share the same W[k] on alternating cycles.
module stream24_lane #(parameter BITS=14, WB=13)(
  input wire mul_clk,low_clk,high_clk,first,high,select_high,
  input wire signed [14:0] x,input wire signed [WB-1:0] w,
  input wire [31:0] bias,output wire [BITS-1:0] result
);
  reg signed [14+WB:0] reduced;
  wire signed [27:0] product={reduced,{(13-WB){1'b0}}};
  reg signed [33:0] low_sum,high_sum;
  always @(posedge mul_clk) reduced<=x*w;

  // X and W have at least one and three zero low bits respectively.
  // Retain the low nibble of the bias separately for exact final rounding.
  wire [33:0] initial_sum={{6{bias[31]}},bias[31:4]};
  wire [33:0] previous=high ? high_sum : low_sum;
  wire [33:0] total=(first ? initial_sum : previous)+{{6{product[27]}},product};
  always @(posedge low_clk) low_sum<=total;
  always @(posedge high_clk) high_sum<=total;

  localparam SHIFT=BITS==16 ? 16 : 17;
  wire signed [37:0] raw={select_high ? high_sum : low_sum,bias[3:0]};
  wire increment=raw[SHIFT-1] && (raw[SHIFT] || |raw[SHIFT-2:0]);
  wire signed [37-SHIFT:0] rounded=raw[37:SHIFT]+increment;
  wire fits=&rounded[37-SHIFT:BITS-1] || !(|rounded[37-SHIFT:BITS-1]);
  assign result=fits ? rounded[BITS-1:0] :
                rounded[37-SHIFT] ? {1'b1,{BITS-1{1'b0}}} : {1'b0,{BITS-1{1'b1}}};
endmodule

module stream24_array #(parameter BITS=14, ROWS=4, WB=13)(
  input wire clk,rst_n,start,writer_busy,
  input wire [511:0] biases,
  output wire x_read,w_read,weight_slot,
  output reg [3:0] tile,output reg [5:0] k,output wire [2:0] slice,
  input wire x_valid,input wire [127:0] xs,input wire [255:0] weights,
  output reg emit,output wire upper,output wire [3:0] result_tile,
  output wire [ROWS*16*BITS-1:0] results,output wire done
);
  localparam FINAL_TILE=98/(2*ROWS);
  localparam HALF_TAIL=99-FINAL_TILE*2*ROWS<=ROWS;
  reg running,phase;
  // A block may reuse the result registers once the writer has accepted
  // its last word. Stop ahead of the last product if the bus is stalled.
  wire issue=running && !(writer_busy && k==63 && !phase);
  assign x_read=issue;
  assign w_read=issue && !phase;
  assign slice={phase,2'b00};
  assign weight_slot=!start && (!running || (w_read && !(HALF_TAIL && tile==FINAL_TILE)));

  reg [10:0] fetched,multiplied,adding;
  reg [4:0] finished;
  reg mul_valid,add_valid;
  reg [15*ROWS-1:0] operand_x;
  reg [16*WB-1:0] operand_w;
  wire [16*ROWS-1:0] row_values;
  if(ROWS==4) assign row_values=fetched[0] ? xs[127:64] : xs[63:0];
  else assign row_values=xs[79:0];
  wire mul_clk,low_clk,high_clk;
  e203_clkgate enable_mul(.clk_in(clk),.clock_en(mul_valid),.test_mode(1'b0),.clk_out(mul_clk));
  e203_clkgate enable_low(.clk_in(clk),.clock_en(add_valid&&!adding[0]),.test_mode(1'b0),.clk_out(low_clk));
  e203_clkgate enable_high(.clk_in(clk),.clock_en(add_valid&&adding[0]),.test_mode(1'b0),.clk_out(high_clk));

  for(genvar i=0;i<ROWS;i=i+1) begin : input_lane
    always @(posedge clk) if(x_valid) operand_x[15*i+:15]<=row_values[16*i+1+:15];
  end
  for(genvar j=0;j<16;j=j+1) begin : column
    always @(posedge clk) if(x_valid && !fetched[0])
      operand_w[WB*j+:WB]<=weights[16*j+16-WB+:WB];
    for(genvar i=0;i<ROWS;i=i+1) begin : lane
      stream24_lane #(.BITS(BITS),.WB(WB)) mac(
        .mul_clk(mul_clk),.low_clk(low_clk),.high_clk(high_clk),
        .first(adding[6:1]==0),.high(adding[0]),.select_high(upper),
        .x(operand_x[15*i+:15]),.w(operand_w[WB*j+:WB]),.bias(biases[32*j+:32]),
        .result(results[(i*16+j)*BITS+:BITS]));
    end
  end
  assign {result_tile,upper}=finished;
  assign done=emit && result_tile==FINAL_TILE && (HALF_TAIL || upper);

  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin
      running<=0;phase<=0;k<=0;tile<=0;mul_valid<=0;add_valid<=0;emit<=0;
    end else begin
      mul_valid<=x_valid;
      add_valid<=mul_valid;
      emit<=add_valid && adding[6:1]==63;
      if(start) begin running<=1;phase<=0;k<=0;tile<=0;end
      else if(issue) begin
        // Skip an empty upper context on the last tile.
        phase<=!(HALF_TAIL && tile==FINAL_TILE) && !phase;
        if(phase || (HALF_TAIL && tile==FINAL_TILE)) begin
          k<=k+1'b1;
          if(k==63) begin
            if(tile==FINAL_TILE) running<=0;
            else tile<=tile+1'b1;
          end
        end
      end
    end
  end
  always @(posedge clk) begin
    if(x_read) fetched<={tile,k,phase};
    if(x_valid) multiplied<=fetched;
    if(mul_valid) adding<=multiplied;
    if(add_valid) finished<={adding[10:7],adding[0]};
  end
`ifndef SYNTHESIS
  always @(posedge clk) if(rst_n) begin
    if(start && running) $fatal(1,"overlapping column groups");
    if(emit && writer_busy) $fatal(1,"result buffer still occupied");
    if(x_valid) begin
      for(integer i=0;i<ROWS;i=i+1) if(row_values[16*i]!==1'b0) $fatal(1,"X alignment");
      if(!fetched[0]) for(integer c=0;c<16;c=c+1)
        if(weights[16*c+:(16-WB)]!==0) $fatal(1,"W alignment");
    end
  end
`endif
endmodule
