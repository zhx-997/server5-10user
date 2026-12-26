// SPDX-License-Identifier: MIT
// One output column. Each dot consumes 64 pairs. Results remain stable
// while tail selects each completed row for the local output SRAM.
`ifndef FC1_HARD_COLUMN
module fc1_column #(parameter ROWS=4)(
  input wire clk,rst_n,clear,valid,last,input wire [2:0] tail,
  input wire [ROWS*16-1:0] x,input wire [15:0] w,input wire [31:0] bias,
  output wire announced,output wire [15:0] y,output wire clipped
`ifndef SYNTHESIS
  ,output wire [39:0] acc
`endif
);
  wire [15:0] result[0:ROWS-1];
  wire [ROWS-1:0] sat;
`ifndef SYNTHESIS
  wire [39:0] sums[0:ROWS-1];
  assign acc=sums[tail[$clog2(ROWS)-1:0]];
`endif
  assign y=result[tail[$clog2(ROWS)-1:0]];
  assign clipped=sat[tail[$clog2(ROWS)-1:0]];
  for(genvar i=0;i<ROWS;i=i+1) begin : lane
    wire v;
    kwt43_dot #(.ANNOUNCE(i==0)) dot(.clk(clk),.rst_n(rst_n),.clear(clear),
      .valid(valid),.last(last),.x(x[16*i+:16]),.w(w),.bias(bias),.out_valid(v),
      .y(result[i]),.saturated(sat[i])
`ifndef SYNTHESIS
      ,.acc(sums[i])
`endif
    );
    if(i==0) assign announced=v;
  end
endmodule
`endif

module fc1_array #(parameter ROWS=4)(
  input wire clk,rst_n,start,clear,input wire [511:0] biases,
  output wire rd_en,output wire [3:0] tile,output reg [5:0] k,
  output wire [2:0] slice,
  input wire pair_valid,input wire [127:0] xs,input wire [255:0] weights,
  output wire commit,output wire [6:0] row,output wire [255:0] y,
  output wire [15:0] saturated,output reg done
`ifndef SYNTHESIS
  ,output wire [639:0] acc
`endif
);
  if(ROWS!=2 && ROWS!=4 && ROWS!=8) begin : invalid
    unsupported_fc1_rows reject();
  end
  reg [6:0] issue_row,head;
  reg [2:0] tail,saved_slice;
  reg issuing,last;
  wire [15:0] announced;
  assign rd_en=rst_n && issuing && !clear;
  assign tile=issue_row[6:3];
  assign slice=issue_row[2:0];
  assign commit=rst_n && !clear && (announced[0] || tail!=0);
  assign row=head+{4'b0,tail};
  wire [16*ROWS-1:0] block=xs[16*saved_slice+:16*ROWS];
  for(genvar j=0;j<16;j=j+1) begin : column
`ifdef FC1_HARD_COLUMN
    if(ROWS!=4) begin : invalid_physical_configuration
      unsupported_column_geometry reject();
    end
    fc1_column mac(
`else
    fc1_column #(.ROWS(ROWS)) mac(
`endif
      .clk(clk),.rst_n(rst_n),.clear(clear||start),
      .valid(pair_valid),.last(last),.tail(tail),.x(block),.w(weights[16*j+:16]),
      .bias(biases[32*j+:32]),.announced(announced[j]),.y(y[16*j+:16]),
      .clipped(saturated[j])
`ifndef SYNTHESIS
      ,.acc(acc[40*j+:40])
`endif
    );
  end
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin
      issuing<=0; issue_row<=0; k<=0; last<=0; head<=0; tail<=0; done<=0; saved_slice<=0;
    end else if(clear||start) begin
      issuing<=start&&!clear; issue_row<=0; k<=0; last<=0; head<=0; tail<=0; done<=0; saved_slice<=0;
    end else begin
      last<=rd_en && k==63;
      if(rd_en) begin
        saved_slice<=slice;
        k<=k+1'b1;
        if(k==63) begin
          if(issue_row+ROWS>=99) issuing<=0;
          else issue_row<=issue_row+ROWS;
        end
      end
      if(commit) begin
        if(row==98) begin done<=1; tail<=0; end
        else if(tail==ROWS-1) begin head<=head+ROWS; tail<=0; end
        else tail<=tail+1'b1;
      end
    end
  end
`ifndef SYNTHESIS
  always @(posedge clk) if(rst_n && !clear && (|announced) && !(&announced))
    $fatal(1,"FC1 column misalignment");
`endif
endmodule
