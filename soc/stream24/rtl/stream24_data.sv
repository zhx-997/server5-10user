// SPDX-License-Identifier: MIT
// X uses eight 1024x16 stripes. The low and high halves of each 128x16
// weight SRAM form the two pages. All data use the original memory ICB.
module stream24_data #(parameter BITS=14, ROWS=4, WB=13)(
  input wire clk,rst_n,input wire [4:0] panels,released,
  input wire scrub,input wire [9:0] scrub_addr,
  input wire task_valid,output wire task_ready,input wire [7:0] scales,
  output wire done_valid,output reg [31:0] status,
  output wire mem_valid,input wire mem_ready,output wire [31:0] mem_addr,mem_wdata,
  output wire mem_read,input wire ret_valid,output wire ret_ready,
  input wire [31:0] ret_rdata,input wire ret_err
);
  reg active,reading,computing,x_loaded;
  reg [4:0] prefetched,completed;
  wire rd_done,array_done,reader_req,writer_req,read_ready,weight_slot;
  wire [1:0] rd_error;
  wire [31:0] read_addr,write_addr;
  wire start=task_ready && task_valid;
  wire valid_task=active && status==0;
  wire prefetch=valid_task && x_loaded && !reading && prefetched<panels && prefetched<=completed+5'd1;
  wire launch=valid_task && !computing && completed<prefetched;
  assign task_ready=rst_n && !active;

  // Record the read/write tag when the engine accepts the command.
  // Responses stay in order even if GPIO stores interrupt a burst.
  reg [3:0] write_tag;
  reg [1:0] head,tail;
  reg [2:0] pending;
  wire is_write=write_tag[head];
  assign mem_valid=valid_task && (writer_req || reader_req) && pending<4;
  assign mem_addr=writer_req?write_addr:read_addr;
  assign mem_read=!writer_req;
  assign ret_ready=pending!=0 && (is_write || read_ready);
  wire accepted=mem_valid && mem_ready;
  wire replied=ret_valid && ret_ready;
  assign done_valid=active && (status!=0 ||
      (completed==16 && !writer_req && !reading && pending==0));
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin head<=0;tail<=0;pending<=0;end
    else begin
      if(accepted) begin write_tag[tail]<=writer_req;tail<=tail+1'b1;end
      if(replied) head<=head+1'b1;
      if(accepted!=replied) pending<=accepted?pending+1'b1:pending-1'b1;
    end
  end
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin
      active<=0;reading<=0;computing<=0;x_loaded<=0;status<=0;prefetched<=0;completed<=0;
    end else if(start) begin
      active<=1;reading<=1;computing<=0;x_loaded<=0;status<=0;prefetched<=0;completed<=0;
    end else if(done_valid) begin
      active<=0;reading<=0;computing<=0;x_loaded<=0;prefetched<=0;completed<=0;
    end else if(active) begin
      if(prefetch) reading<=1;
      if(launch) computing<=1;
      if(rd_done) begin
        reading<=0;
        if(rd_error!=0) status<={30'b0,rd_error};
        else if(!x_loaded) x_loaded<=1;
        else prefetched<=prefetched+1'b1;
      end
      if(array_done) begin computing<=0;completed<=completed+1'b1;end
      if(replied && ret_err) status<=32'd3;
    end
  end

  wire x_write,w_write,b_write;
  wire [4:0] x_block;
  wire [5:0] value_k;
  wire [1:0] w_quad;
  wire [3:0] bias_index;
  wire [31:0] bias_data;
  wire [63:0] values;
  fc1_reader reader(.clk(clk),.rst_n(rst_n),.start(start||prefetch),.weights(prefetch),
    .group_index(prefetched[3:0]),.sx(scales[3:0]),.sw(scales[7:4]),
    .released(released),.weight_slot(weight_slot),
    .xb(32'ha0001000),.wb(32'ha0005000),.bb(32'ha0016000),
    .done(rd_done),.error(rd_error),.mem_valid(reader_req),.addr(read_addr),
    .mem_ready(accepted&&!writer_req),.ret_valid(ret_valid && pending!=0 && !is_write),
    .ret_err(ret_err),.ret_data(ret_rdata),.ret_ready(read_ready),
    .x_write(x_write),.w_write(w_write),.b_write(b_write),.x_block(x_block),
    .value_k(value_k),.w_quad(w_quad),.values(values),
    .bias_index(bias_index),.bias_data(bias_data),.output_keys());

  wire [3:0] tile,result_tile;
  wire [5:0] k;
  wire [2:0] slice;
  wire x_read,x_valid,w_read,emit,upper;
  wire [127:0] xs;
  wire [255:0] weights;
  wire [ROWS*16*BITS-1:0] results;
  reg [511:0] bias_page [0:1];
  wire wipe=scrub && scrub_addr<128;
  if(ROWS==4) begin : aligned
    fc1_xram #(.ROWS(4)) inputs(.clk(clk),.rst_n(rst_n),.scrub(scrub),.scrub_addr(scrub_addr),
      .wr_en(x_write),.wr_block(x_block),.wr_k(value_k),.wr_data(values),
      .rd_en(x_read),.rd_tile(tile),.slice(slice),.rd_k(k),.rd_valid(x_valid),.rd_data(xs));
  end else if(ROWS==5) begin : rotated
    stream24_x5 inputs(.clk(clk),.rst_n(rst_n),.scrub(scrub),.scrub_addr(scrub_addr),
      .wr_en(x_write),.wr_block(x_block),.wr_k(value_k),.wr_data(values),
      .rd_en(x_read),.tile(tile),.upper(slice[2]),.rd_k(k),.rd_valid(x_valid),.rd_data(xs[79:0]));
    assign xs[127:80]=0;
  end else begin : unknown_width
    unsupported_stream24_array reject();
  end
  for(genvar p=0;p<2;p=p+1) begin : page
    always @(posedge clk) begin
      if(wipe) bias_page[p]<=0;
      else if(b_write && prefetched[0]==p)
        bias_page[p][32*bias_index+:32]<=bias_data;
    end
  end
  for(genvar c=0;c<16;c=c+1) begin : column
    wire put=w_write && w_quad==c/4;
    wire [6:0] addr=wipe?scrub_addr[6:0]:put?{prefetched[0],value_k}:{completed[0],k};
    kwt_sp_ram #(.AW(7)) w(.clk(clk),.en(wipe||put||w_read),.we(wipe||put),
      .addr(addr),.wdata(wipe?16'b0:values[16*(c%4)+:16]),.rdata(weights[16*c+:16]));
  end
  stream24_array #(.BITS(BITS),.ROWS(ROWS),.WB(WB)) array_unit(.clk(clk),.rst_n(rst_n),.start(launch),
    .writer_busy(writer_req),.biases(bias_page[completed[0]]),
    .x_read(x_read),.w_read(w_read),.weight_slot(weight_slot),.tile(tile),.k(k),.slice(slice),
    .x_valid(x_valid),.xs(xs),.weights(weights),.emit(emit),.upper(upper),
    .result_tile(result_tile),.results(results),.done(array_done));
  stream24_writer #(.BITS(BITS),.ROWS(ROWS)) writer(.clk(clk),.rst_n(rst_n),.emit(emit),.upper(upper),
    .tile(result_tile),.group_id(completed[3:0]),.results(results),.scrub(scrub),
    .valid(writer_req),.ready(accepted && writer_req),.addr(write_addr),.data(mem_wdata));
`ifndef SYNTHESIS
  always @(posedge clk) if(rst_n) begin
    if(w_read && w_write) $fatal(1,"simultaneous use of single-port W bank");
    if(w_write && computing && prefetched[0]==completed[0]) $fatal(1,"overwriting current W");
    if(x_read && !x_loaded) $fatal(1,"premature operand read");
    if(released>16 || prefetched>panels || completed>prefetched) $fatal(1,"invalid progress");
    if(ret_valid && pending==0) $fatal(1,"response without a tag");
    if(pending>4) $fatal(1,"tag overflow");
  end
`endif
endmodule
