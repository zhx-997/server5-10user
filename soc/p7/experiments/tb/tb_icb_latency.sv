`timescale 1ns/1ps
// 单在途 ICB 主机吞吐对照：从机在命令握手后一拍返回应答，消费者同拍接收。
module tb_icb_latency;
    reg clk=0,rst_n=0;
    always #3.333333 clk=~clk;
    wire req_ready,ret_valid,ret_err,cmd_valid,cmd_read,rsp_ready,idle;
    wire [31:0] cmd_addr,cmd_wdata,ret_rdata;
    wire [1:0] cmd_size;
    reg rsp_valid=0;
    reg [31:0] rsp_rdata=0;
    integer accepted=0,completed=0,cycles=0,first_accept=0,last_complete=0;
    wire req_valid=accepted<256;
    kwt43_icb_master dut(.clk(clk),.rst_n(rst_n),.req_valid(req_valid),.req_ready(req_ready),
        .req_addr(32'h1000+accepted*4),.req_wdata(~accepted),.req_read(accepted[0]),
        .cmd_valid(cmd_valid),.cmd_ready(1'b1),.cmd_addr(cmd_addr),.cmd_wdata(cmd_wdata),
        .cmd_read(cmd_read),.cmd_size(cmd_size),.rsp_valid(rsp_valid),.rsp_ready(rsp_ready),
        .rsp_rdata(rsp_rdata),.rsp_err(1'b0),.ret_valid(ret_valid),.ret_ready(1'b1),
        .ret_rdata(ret_rdata),.ret_err(ret_err),.idle(idle));
    always @(posedge clk)begin
        if(rst_n)cycles<=cycles+1;
        rsp_valid<=cmd_valid;
        if(cmd_valid)rsp_rdata<=cmd_addr^cmd_wdata;
        if(rst_n&&req_valid&&req_ready)begin
            if(accepted==0)first_accept=cycles;
            accepted<=accepted+1;
        end
        if(rst_n&&ret_valid)begin
            if(ret_rdata!==((32'h1000+completed*4)^(~completed)))$fatal(1,"DATA %0d",completed);
            completed<=completed+1;
            if(completed==255)begin
                last_complete=cycles;
                $display("ICB_LATENCY_PASS transfers=256 accept_to_last_return=%0d steady_cycles=%0d",last_complete-first_accept+1,last_complete-first_accept);
                $finish;
            end
        end
    end
    initial begin repeat(4)@(negedge clk);rst_n=1;end
    initial begin #100000;$fatal(1,"TIMEOUT");end
endmodule
