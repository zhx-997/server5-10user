`timescale 1ns/1ps
module tb_icb_turnover;
    reg clk=0,rst_n=0,ret_ready=1;
    integer accepted=0,issued=0,completed=0,cycles=0;
    wire req_valid=accepted<64;
    wire req_ready,ret_valid,ret_err,cmd_valid,cmd_read,rsp_ready,idle;
    wire [31:0] cmd_addr,cmd_wdata,ret_rdata;
    wire [1:0] cmd_size;
    always #3.333333 clk=~clk;
    kwt43_icb_master dut(.clk(clk),.rst_n(rst_n),.req_valid(req_valid),.req_ready(req_ready),
        .req_addr(accepted*4),.req_read(accepted[0]),.req_wdata(~accepted),
        .cmd_valid(cmd_valid),.cmd_ready(1'b1),.cmd_addr(cmd_addr),.cmd_read(cmd_read),
        .cmd_wdata(cmd_wdata),.cmd_size(cmd_size),.rsp_valid(cmd_valid),.rsp_ready(rsp_ready),
        .rsp_rdata(cmd_addr+32'd7),.rsp_err(1'b0),.ret_valid(ret_valid),.ret_ready(ret_ready),
        .ret_rdata(ret_rdata),.ret_err(ret_err),.idle(idle));
    initial begin repeat(3)@(negedge clk);rst_n=1;end
    always @(posedge clk)if(rst_n)begin
        cycles<=cycles+1;
        if(req_valid&&req_ready)accepted<=accepted+1;
        if(cmd_valid)begin
            if(!rsp_ready || cmd_addr!==4*issued || cmd_wdata!==~issued || cmd_read!==issued[0] || cmd_size!==2)
                $fatal(1,"TURNOVER_COMMAND %0d",issued);
            issued<=issued+1;
        end
        if(ret_valid&&ret_ready)begin
            if(ret_err!==0 || ret_rdata!==4*completed+7)$fatal(1,"TURNOVER_RESPONSE");
            completed<=completed+1;
        end
        if(cycles==129)begin
            if(!idle || accepted!=64 || issued!=64 || completed!=64)$fatal(1,"TURNOVER_COUNT");
            $display("ICB_TURNOVER_PASS transfers=%0d cycles=%0d",completed,cycles);$finish;
        end
    end
endmodule
