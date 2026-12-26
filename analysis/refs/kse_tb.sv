// Compare each layer at the 32-bit output interface with the published traces.
module kse_tb;
  bit clk,rst_n,cmd_valid,cmd_in_en,cmd_out_en,act_in_valid,act_out_ready;
  bit [3:0] cmd_layer;
  wire cmd_ready,param_ready,act_in_ready,act_out_valid,done,busy;
  reg [31:0] params[0:79007],act_in_data;
  reg [7:0] src[0:6335],golden[0:76031],final_ref[0:6335];
  wire [31:0] act_out_data;
  integer sent,words,cycles,rows;
  bit feed;
  wire param_valid=feed && sent<79008;
  wire [31:0] param_data=param_valid ? params[sent] : 32'd0;
  always #5 clk=~clk;
  kse_top dut(.*);
  always @(posedge clk) begin
    if(!rst_n) begin sent<=0; cycles<=0; end
    else begin
      cycles<=cycles+1;
      if(cycles>1000000) $fatal(1,"timeout");
      if(param_valid && param_ready) sent<=sent+1;
      if(dut.pf_valid && dut.pf_ready) rows++;
      if(act_out_valid && act_out_ready) begin
        if(words>=1584) $fatal(1,"overrun");
        for(int i=0;i<4;i++) begin
          if(act_out_data[8*i+:8]!==golden[cmd_layer*6336+4*words+i])
            $fatal(1,"KSE layer=%0d byte=%0d",cmd_layer,4*words+i);
          if(cmd_layer==11 && act_out_data[8*i+:8]!==final_ref[4*words+i])
            $fatal(1,"KSE final byte=%0d",4*words+i);
        end
        words++;
      end
    end
  end
  string data,prefix;
  initial begin
    if(!$value$plusargs("DATA=%s",data)) $fatal(1,"missing DATA");
    $readmemh({data,"/params/params.hex"},params);
    for(int s=0;s<2;s++) begin
      prefix=$sformatf("%s/samples/s%02d_",data,s);
      $readmemh({prefix,"sample_input.hex"},src);
      $readmemh({prefix,"sample_output.hex"},final_ref);
      $readmemh({prefix,"output.hex"},golden);
      rst_n=0; feed=0; act_out_ready=1;
      repeat(6) @(negedge clk);
      rst_n=1; repeat(2) @(negedge clk);
      for(int l=0;l<12;l++) begin
        rows=0; words=0;
        cmd_layer=l; cmd_valid=1; cmd_in_en=l==0; cmd_out_en=1;
        do @(posedge clk); while(!cmd_ready);
        @(negedge clk); cmd_valid=0; feed=1;
        if(l==0) begin
          act_in_valid=1;
          for(int i=0;i<6336;i+=4) begin
            act_in_data={src[i+3],src[i+2],src[i+1],src[i]};
            do @(posedge clk); while(!act_in_ready);
            @(negedge clk);
          end
          act_in_valid=0;
        end
        do @(posedge clk); while(!done);
        @(negedge clk);
        if(rows!=1646 || words!=1584) $fatal(1,"KSE rows=%0d outputs=%0d",rows,words);
        $display("KSE sample=%0d layer=%0d rows=%0d outputs=%0d",s,l,rows,words);
      end
      if(sent!=79008) $fatal(1,"KSE params=%0d",sent);
    end
    $display("KSE_PASS samples=2 layers=24 bytes=152064");
    $finish;
  end
endmodule
