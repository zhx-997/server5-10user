// Preserve the same constant bits as the parent dot product, in both versions.
module aligned(input clk,rst_n,clear,in_valid,in_last,
               input [15:0] in_x,in_w,
               output out_valid,out_last,output [31:0] out_product);
  kwt_mul16_pipe u(.clk(clk),.rst_n(rst_n),.clear(clear),
    .in_valid(in_valid),.in_last(in_last),.in_x({in_x[15:1],1'b0}),
    .in_w({in_w[15:3],3'b0}),.out_product(out_product),
    .out_last(out_last),.out_valid(out_valid));
endmodule
