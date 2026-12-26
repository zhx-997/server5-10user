// Structure only. Technology mapping requires the actual macro libraries.
(* blackbox *) module RAMSP8KX32(
  input wire CLK,CEN,GWEN,RET1N,input wire [31:0] WEN,D,
  output wire [31:0] Q,input wire [12:0] A,input wire [2:0] EMA,input wire [1:0] EMAW);
endmodule
(* blackbox *) module RAMSP4KX64(
  input wire CLK,CEN,GWEN,RET1N,input wire [63:0] WEN,D,
  output wire [63:0] Q,input wire [11:0] A,input wire [2:0] EMA,input wire [1:0] EMAW);
endmodule
