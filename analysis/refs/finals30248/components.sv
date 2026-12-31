// The public insertion points straddle the platform memory decoder.
// Keep both sides as external ports for the area measurement.
module finals30248_components(
  input wire clk, rst_n,
  input wire u_cmd_valid, u_cmd_read, u_rsp_ready,
  input wire [31:0] u_cmd_addr, u_cmd_wdata, input wire [3:0] u_cmd_wmask,
  output wire u_cmd_ready, u_rsp_valid, u_rsp_err, output wire [31:0] u_rsp_rdata,
  output wire f_cmd_valid, f_cmd_read, f_rsp_ready,
  output wire [31:0] f_cmd_addr, f_cmd_wdata, output wire [3:0] f_cmd_wmask,
  input wire f_cmd_ready, f_rsp_valid, f_rsp_err, input wire [31:0] f_rsp_rdata,
  input wire cmd_valid, cmd_read, rsp_ready,
  input wire [31:0] cmd_addr, cmd_wdata, input wire [3:0] cmd_wmask,
  output wire cmd_ready, rsp_valid, rsp_err, output wire [31:0] rsp_rdata
);
  wire task_start, stream_mode, busy, done, fault;
  wire [31:0] source_base, result_base, cycles;
  wire [13:0] source_requests, source_writes, source_acks, source_reads;
  wire [15:0] result_words;
  wire m_cmd_valid, m_cmd_ready, m_cmd_read, m_rsp_valid, m_rsp_ready, m_rsp_err;
  wire [31:0] m_cmd_addr, m_cmd_wdata, m_rsp_rdata;
  wire [3:0] m_cmd_wmask;

  kwt_soc_engine_attachment engine(.*);
  kwt_sysmem_csr csr(.*);
  kwt_shared_sram512 shared(.clk(clk),.rst_n(rst_n),
    .cmd_valid(m_cmd_valid),.cmd_ready(m_cmd_ready),.cmd_read(m_cmd_read),
    .cmd_addr(m_cmd_addr),.cmd_wdata(m_cmd_wdata),.cmd_wmask(m_cmd_wmask),
    .rsp_valid(m_rsp_valid),.rsp_ready(m_rsp_ready),.rsp_rdata(m_rsp_rdata),.rsp_err(m_rsp_err));
endmodule

module CLKLANAQV4_12TR40(input wire CK, E, TE, output wire Q);
  CLKGATE_X1 gate(.CK(CK), .E(E || TE), .GCK(Q));
endmodule

// Eight 1024x32 macros replace one 8192x32 bank. Keep all mask bits.
module RAMSP8KX32(
  input wire CLK,CEN,GWEN,RET1N, input wire [2:0] EMA, input wire [1:0] EMAW,
  input wire [12:0] A, input wire [31:0] WEN,D, output wire [31:0] Q
);
  wire [31:0] data[0:7];
  reg [2:0] bank;
  always @(posedge CLK) if (!CEN && GWEN) bank <= A[12:10];
  for (genvar i=0;i<8;i=i+1) begin: banks
    fakeram45_1024x32 ram(.clk(CLK),.ce_in(!CEN && A[12:10]==i),.we_in(!GWEN),
      .wd_in(D),.w_mask_in(~WEN),.addr_in(A[9:0]),.rd_out(data[i]));
  end
  assign Q=data[bank];
endmodule
