// SPDX-License-Identifier: MIT
// 只观察装载口的完整写事务。仲裁器仅允许一个未决响应，允许同拍交接。
// 固定布局下每页 16 列。每次启动先提交 0，再按 1..16 提交已写完的页数。
module kwt_panel_release (
    input wire clk, rst_n,
    input wire load_fire, load_read, ack, err,
    input wire [31:0] load_addr, load_data,
    input wire [3:0] load_mask,
    input wire read_request,
    input wire [31:0] address,
    output wire blocked
);
    localparam [31:0] DOORBELL = 32'ha0000040;
    localparam [19:0] FIRST = 20'ha0005;
    reg pending, armed;
    reg [4:0] next_count, committed;
    localparam [31:0] ARM = 32'h4b74b400;
    wire marker = !load_read && load_addr == DOORBELL && load_mask == 4'hf
                  && load_data[31:5] == ARM[31:5] && load_data[4:0] <= 16;
    wire [19:0] page = address[31:12];
    wire weight = page >= FIRST && page < FIRST + 20'd16;
    wire [4:0] index = page[4:0] - FIRST[4:0];
    assign blocked = read_request && weight && index >= committed;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pending <= 1'b0;
            armed <= 0;
            next_count <= 0;
            committed <= 0; // 复位后禁止读取任何权重组
        end else begin
            if (ack && pending && !err) begin
                if (next_count == 0) armed <= 1;
                if (next_count == 0 || (armed && next_count == committed + 5'd1))
                    committed <= next_count;
            end
            if (load_fire) begin
                pending <= marker;
                next_count <= load_data[4:0];
            end else if (ack) pending <= 1'b0;
        end
    end
endmodule
