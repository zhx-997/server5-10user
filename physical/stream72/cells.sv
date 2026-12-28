// Interface declarations for structural verification only. No timing or area model.
(* blackbox *) module RAMSP128X16(
    input wire CLK, CEN, GWEN, RET1N,
    input wire [15:0] WEN, D, output wire [15:0] Q,
    input wire [6:0] A, input wire [2:0] EMA, input wire [1:0] EMAW);
endmodule
(* blackbox *) module RAMSP1024X16(
    input wire CLK, CEN, GWEN, RET1N,
    input wire [15:0] WEN, D, output wire [15:0] Q,
    input wire [9:0] A, input wire [2:0] EMA, input wire [1:0] EMAW);
endmodule
