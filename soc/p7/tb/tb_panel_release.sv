`timescale 1ns/1ps
module tb_panel_release;
    reg clk=0,rst_n=0,load_fire=0,load_read=0,ack=0,err=0,read_request=1;
    reg [31:0] load_addr=32'ha0000040,load_data=0,address=0;
    reg [3:0] load_mask=15;
    wire blocked;
    integer checks=0;
    kwt_panel_release dut(.*);
    always #3.333333 clk=~clk;
    task automatic probe(input integer ready_pages);
        begin
            for(integer n=-1;n<=16;n=n+1)begin
                address=32'ha0005000+n*4096+4092;
                read_request=1;#0.01;
                if(blocked!==(n>=ready_pages && n<16))$fatal(1,"PANEL_RANGE %0d %0d",n,ready_pages);
                read_request=0;#0.01;
                if(blocked!==0)$fatal(1,"PANEL_WRITE");
                checks=checks+2;
            end
        end
    endtask
    task automatic mark(input integer n,before_count,after_count,input bit fail);
        begin
            @(negedge clk);load_fire=1;load_data=32'h4b74b400+n;
            @(negedge clk);load_fire=0;probe(before_count);
            repeat(3)@(negedge clk);
            ack=1;err=fail;
            @(negedge clk);ack=0;err=0;probe(after_count);
        end
    endtask
    initial begin
        repeat(3)@(negedge clk);rst_n=1;probe(16);
        mark(0,16,0,0);
        mark(2,0,0,0);
        mark(1,0,0,1);
        load_mask=3;mark(1,0,0,0);load_mask=15;
        load_read=1;mark(1,0,0,0);load_read=0;
        load_addr=32'ha0000044;mark(1,0,0,0);load_addr=32'ha0000040;
        for(integer n=1;n<=16;n=n+1)mark(n,n-1,n,0);
        mark(0,16,0,0);
        @(negedge clk);load_fire=1;load_data=32'h4b74b401;
        @(negedge clk);load_fire=0;rst_n=0;
        @(negedge clk);rst_n=1;ack=1;
        @(negedge clk);ack=0;probe(16);
        $display("PANEL_RELEASE_PASS checks=%0d",checks);
        $finish;
    end
endmodule
