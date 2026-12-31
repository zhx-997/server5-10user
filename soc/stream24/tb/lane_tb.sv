`timescale 1ns/1ps
// Independent 64-bit arithmetic check of the two physical accumulator
// registers. Each operand pair is multiplied at its actual signed width.
module lane_tb #(parameter BITS=14, WB=11);
  localparam SHIFT=BITS==16?16:17;
  localparam signed [63:0] STEP=64'sd1<<SHIFT;
  reg mul_clk=0,low_clk=0,high_clk=0,first=0,high=0,select_high=0;
  reg signed [14:0] x;
  reg signed [WB-1:0] w;
  reg signed [31:0] bias;
  wire [BITS-1:0] result;
  stream24_lane #(.BITS(BITS),.WB(WB)) dut(.*);
  reg signed [63:0] sum[0:1],xp,wp,magnitude,rounded,residue;
  integer tests=0,positive_sat=0,negative_sat=0,ties=0;
  integer seed=19347;
  initial begin
    for(integer n=0;n<1024;n++) begin
      if(n<99) bias=(n/3-16)*STEP+STEP/2+n%3-1;
      else if(n<105) bias=n%2==0 ? 32'h80000000:32'h7fffffff;
      else bias=$random(seed);
      sum[0]=bias;sum[1]=bias;
      for(integer k=0;k<64;k++) begin
        for(integer phase=0;phase<2;phase++) begin
          first=k==0;
          high=phase;
          if(n<99) begin x=0;w=0;end
          else if(n<105) begin
            x=-16384;
            w=phase==0 ? -(1<<(WB-1)) : (1<<(WB-1))-1;
          end else begin x=$random(seed);w=$random(seed);end
          xp=x;wp=w;
          sum[phase]=sum[phase]+((xp*wp)<<<(17-WB));
          #1 mul_clk=1; #1 mul_clk=0;
          if((n+phase+k)%11==0) #3;
          #1 low_clk=!phase; high_clk=phase;
          #1 low_clk=0; high_clk=0;
        end
      end
      for(integer phase=0;phase<2;phase++) begin
        select_high=phase;
        #1;
        magnitude=sum[phase]<0 ? -sum[phase] : sum[phase];
        rounded=magnitude/STEP;
        residue=magnitude%STEP;
        if(residue==STEP/2) ties++;
        if(residue>STEP/2 || (residue==STEP/2 && rounded[0])) rounded++;
        if(sum[phase]<0) rounded=-rounded;
        if(rounded>=(64'sd1<<(BITS-1))) begin
          rounded=(64'sd1<<(BITS-1))-1;positive_sat++;
        end
        if(rounded< -(64'sd1<<(BITS-1))) begin
          rounded= -(64'sd1<<(BITS-1));negative_sat++;
        end
        if(result!==rounded[BITS-1:0])
          $fatal(1,"lane n=%0d phase=%0d sum=%0d expected=%0d got=%0d",n,phase,sum[phase],rounded,$signed(result));
        tests++;
      end
    end
    if(tests!=2048 || positive_sat==0 || negative_sat==0 || ties<66) $fatal(1,"coverage");
    $display("LANE_PASS w=%0d y=%0d dots=%0d ties=%0d sat_pos=%0d sat_neg=%0d",
             WB,BITS,tests,ties,positive_sat,negative_sat);
    $finish;
  end
endmodule
