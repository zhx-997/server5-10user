`timescale 1ns/1ps
module uart_tb;
  bit clk,rst_n,sel,en,wr;
  reg [31:0] a,d;
  wire [31:0] q;
  wire tx,evt,ready,err;
  reg [31:0] rng=32'h6b17ac09;
  integer issued=0,rejected=0,reads=0,edges=0;
  bit prev_tx;
  always #5 clk=~clk;
  apb_uart_sv #(.APB_ADDR_WIDTH(32)) dut(
    .CLK(clk),.RSTN(rst_n),.PADDR(a),.PWDATA(d),.PWRITE(wr),.PSEL(sel),.PENABLE(en),
    .PRDATA(q),.PREADY(ready),.PSLVERR(err),.rx_i(tx),.tx_o(tx),.event_o(evt));
  task automatic access(input bit write,input integer reg_id,input reg [7:0] data);
    @(negedge clk); sel=1;en=0;wr=write;a=reg_id*4;d=data;
    @(negedge clk); en=1;
    @(negedge clk); sel=0;en=0;wr=0;
  endtask
  always @(posedge clk) if(rst_n) begin
    if(ready!==1 || err!==0) $fatal(1,"APB protocol");
    if(tx!=prev_tx) edges++;
    prev_tx<=tx;
    if(dut.fifo_tx_valid) begin
      if(!sel || !en || !wr || a!=0 || dut.fifo_tx_data!==d[7:0]) $fatal(1,"THR write");
      if(dut.uart_tx_fifo_i.full) rejected++;
      else issued++;
    end
    if(sel && en && !wr) reads++;
    $display("PINS %h %b %b %h %h %b",q,tx,evt,dut.tx_elements,dut.rx_elements,dut.fifo_tx_valid);
  end
  initial begin
    repeat(6) @(negedge clk);
    for(integer epoch=0;epoch<3;epoch++)begin
      rst_n=1;
      access(1,3,8'h83);access(1,0,8'd11);access(1,1,0);
      access(0,0,0);access(1,3,8'h03);
      for(integer i=0;i<48;i++)access(1,0,i);
      for(integer i=0;i<1024;i++)begin
        rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};
        access(rng[0],rng[3:1],rng[15:8]);
      end
      repeat(256) @(negedge clk);
      rst_n=0;repeat(4) @(negedge clk);
    end
    if(issued==0 || rejected==0 || reads==0 || edges==0) $fatal(1,"coverage");
    $display("UART_PASS issued=%0d full=%0d reads=%0d edges=%0d",issued,rejected,reads,edges);
    $finish;
  end
endmodule
