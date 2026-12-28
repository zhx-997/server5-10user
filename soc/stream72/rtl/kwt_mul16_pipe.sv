// SPDX-License-Identifier: MIT
// FC1 specialization. kwt43_dot clears X[0] and W[2:0] before this module.
// Keep all significant bits, and restore four zeros only at the output.
module kwt_mul16_pipe (
  input wire clk, rst_n, clear, in_valid, in_last,
  input wire signed [15:0] in_x, in_w,
  output reg out_valid, out_last,
  output wire signed [31:0] out_product
);
  reg v1,v2,v3,last1,last2,last3;
  reg signed [14:0] x;
  reg signed [12:0] w;
  wire signed [5:0] wl = $signed({1'b0,w[4:0]});
  wire signed [7:0] wh = $signed(w[12:5]);
  // L = x * unsigned(w[4:0]); H = x * signed(w[12:5]).
  // x*w = L + H*32. Both partial products are held at full precision.
  reg signed [20:0] lo;
  reg signed [22:0] hi;
  wire [27:0] ext = {{7{lo[20]}},lo};
  wire [11:0] middle = {1'b0,ext[15:5]} + {1'b0,hi[10:0]};
  reg [15:0] lower;
  reg [11:0] upper_l,upper_h;
  reg carry;
  reg [27:0] product;
  assign out_product = {product,4'b0};

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      v1<=0; v2<=0; v3<=0; out_valid<=0;
      last1<=0; last2<=0; last3<=0; out_last<=0;
    end else if (clear) begin
      v1<=0; v2<=0; v3<=0; out_valid<=0;
      last1<=0; last2<=0; last3<=0; out_last<=0;
    end else begin
      v1<=in_valid; v2<=v1; v3<=v2; out_valid<=v3;
      last1<=in_valid && in_last; last2<=last1; last3<=last2; out_last<=last3;
    end
  end

  // No data is observed after reset or flush until a new valid transaction
  // has traversed all four stages. Keep data stable during pipeline bubbles.
  always @(posedge clk) begin
    if (in_valid) begin x<=in_x[15:1]; w<=in_w[15:3]; end
    if (v1) begin lo<=x*wl; hi<=x*wh; end
    if (v2) begin
      lower<={middle[10:0],lo[4:0]};
      upper_l<=ext[27:16]; upper_h<=hi[22:11]; carry<=middle[11];
    end
    if (v3) product<={upper_l+upper_h+{11'b0,carry},lower};
  end
`ifndef SYNTHESIS
  always @(posedge clk) if (rst_n && !clear && in_valid &&
    ({in_x[0],in_w[2:0]} !== 4'b0)) $fatal(1,"FC1_ALIGNMENT");
`endif
endmodule
