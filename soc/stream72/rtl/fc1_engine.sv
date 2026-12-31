// SPDX-License-Identifier: MIT
// Only the memory ICB below reaches the original E203 system decoder.
// PPI accesses the two GPIO registers. The processor owns both when idle.
module fc1_engine #(parameter ROWS=4)(
  input wire clk,rst_n,launch,input wire [31:0] cfg,
`ifdef FC1_STREAM24
  input wire cpu_store,
`endif
  output reg active,clean,output reg [7:0] status,
  output wire p_valid,p_read,input wire p_ready,
  output wire [31:0] p_addr,p_data,input wire p_rsp,p_err,input wire [31:0] p_rdata,
  output reg m_valid,m_read,input wire m_ready,
  output reg [31:0] m_addr,m_data,input wire m_rsp,m_err,input wire [31:0] m_rdata,
  output wire m_accept
);
  reg [31:0] command;
  reg start,started,core_reset_n;
  wire clearing=command[0];
  wire [4:0] panels;
  wire [7:0] fault;
  wire scrub,x_done,loaded,loader_idle;
  wire [9:0] scrub_addr;
  wire load_valid,load_ready,load_ack;
  wire [31:0] load_addr,load_data;
  wire engine_ready,core_done,core_busy;
  wire [31:0] core_status;
  wire request,ready,read,reply_ready,reply;
  wire [31:0] address,data;
  wire drained;
  wire failed=status!=0;
  wire run=active && !clearing && !start && !failed;
`ifdef FC1_STREAM24
  localparam MIN_PERIOD=3;
  localparam MIN_WEIGHT_SHIFT=16-`FC1_WEIGHT_BITS;
  // Only a completed run following a certified clear can bound the
  // addresses to erase. Reset, errors and CPU writes force a full sweep.
  reg known_writes,bounded_clear;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin known_writes<=0;bounded_clear<=0;end
    else if(launch && !active) begin
      bounded_clear<=known_writes && cfg[0] && !cfg[2];
      known_writes<=0;
    end else if(cpu_store) known_writes<=0;
    else if(run && core_done && core_status==0 && loaded && drained && fault==0)
      known_writes<=1;
  end
  wire [4:0] released;
  wire x_available=command[7]?released!=0:x_done;
`else
  localparam MIN_PERIOD=5;
  localparam MIN_WEIGHT_SHIFT=3;
  wire x_available=command[7]?x_done:loaded;
`endif
  wire begin_core=run && !started && x_available;

  fc1_loader loader(.clk(clk),.rst_n(rst_n),.start(start),.clear(clearing),.abort_run(failed),
`ifdef FC1_STREAM24
    .released(released),.bounded_clear(bounded_clear),
`endif
    .fast(command[6]),.period(command[31:24]),
    .p_valid(p_valid),.p_read(p_read),.p_ready(p_ready),.p_addr(p_addr),.p_data(p_data),
    .p_rsp(p_rsp),.p_err(p_err),.p_rdata(p_rdata),
    .valid(load_valid),.ready(load_ready),.addr(load_addr),.data(load_data),.ack(load_ack),
    .scrub(scrub),.scrub_addr(scrub_addr),.x_done(x_done),.panels(panels),
    .done(loaded),.idle(loader_idle),.fault(fault));

`ifdef FC1_STREAM24
  stream24_data #(.BITS(`FC1_BITS),.ROWS(ROWS),.WB(`FC1_WEIGHT_BITS)) datapath(
    .released(released),.scales(command[19:12]),
    .clk(clk),.rst_n(core_reset_n),.panels(panels),.scrub(scrub),.scrub_addr(scrub_addr),
    .task_valid(begin_core),.task_ready(engine_ready),.done_valid(core_done),.status(core_status),
    .mem_valid(request),.mem_ready(ready),
`else
  fc1_data #(.MEM_BASE(32'ha0000000),.MEM_BYTES(524288),.ROWS(ROWS)) datapath(
    .clk(clk),.rst_n(core_reset_n),.panels(panels),.scrub(scrub),.scrub_addr(scrub_addr),
    .task_valid(begin_core),.task_ready(engine_ready),.task_layer(command[11:8]),
    .task_scales(command[23:12]),.task_x(32'ha0001000),.task_w(32'ha0005000),
    .task_b(32'ha0016000),.task_y(32'ha0018000),
    .done_valid(core_done),.done_ready(1'b1),.busy(core_busy),.status(core_status),
    .sat_count(),.core_cycles(),.mem_valid(request),.mem_ready(ready),
`endif
    .mem_addr(address),.mem_wdata(data),.mem_read(read),.ret_valid(reply),
    .ret_ready(reply_ready),.ret_rdata(m_rdata),.ret_err(m_err));

  // The original decoder has its own request buffer. Queue only response
  // ownership, never data from a bypass or a second SRAM interface.
  reg [3:0] owners;
  reg [1:0] tail,head;
  reg [2:0] used;
  reg is_load;
  wire push=m_valid && m_ready;
  wire current_load=owners[head];
  wire response=m_rsp && used!=0;
  assign m_accept=used!=0 && (current_load || failed || reply_ready);
  wire pop=response && m_accept;
  assign load_ack=pop && current_load;
  assign reply=response && !current_load && !failed;
  wire slot=active && !failed && (!m_valid || m_ready) && (used<3 || (used==3 && !m_valid));
  assign load_ready=slot;
  assign ready=slot && !load_valid;
  wire issue=slot && (load_valid || request);
  assign drained=!m_valid && used==0;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin m_valid<=0; head<=0; tail<=0; used<=0; end
    else begin
      if(push || !m_valid) m_valid<=issue;
      if(push) begin owners[tail]<=is_load; tail<=tail+1'b1; end
      if(pop) head<=head+1'b1;
      if(push!=pop) used<=push?used+3'd1:used-3'd1;
    end
  end
  always @(posedge clk) if(issue) begin
    m_addr<=load_valid?load_addr:address;
    m_data<=load_valid?load_data:data;
    m_read<=!load_valid && read;
    is_load<=load_valid;
  end

  wire invalid=cfg[1:0]!=1 && (cfg[1:0]!=2 || !clean || cfg[11:8]>=12 ||
    cfg[15:12]<1 || cfg[15:12]>5 || cfg[19:16]<MIN_WEIGHT_SHIFT || cfg[19:16]>5 ||
    cfg[23:20]>5 || (cfg[6] && cfg[31:24]<MIN_PERIOD));
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin
      active<=0; clean<=0; status<=0; command<=0; start<=0; started<=0; core_reset_n<=0;
    end else begin
      start<=0;
`ifdef FC1_STREAM24
      if(cpu_store) clean<=0;
`endif
      if(launch && !active) begin
        command<=cfg;
        clean<=0; started<=0; status<=invalid?8'h25:8'h00;
        start<=!invalid; active<=!invalid; core_reset_n<=!invalid;
      end else if(active && !start) begin
        if(begin_core && engine_ready) started<=1;
        if(failed) begin
          core_reset_n<=0;
          if(drained && loader_idle) active<=0;
        end else if(pop && m_err) status<=8'h26;
        else if(fault!=0) status<=fault;
        else if(clearing && loaded && drained) begin clean<=1; active<=0; end
        else if(!clearing && core_done) begin
          if(core_status!=0) begin
            status<=8'h30|core_status[7:0];
`ifdef FC1_STREAM24
            core_reset_n<=0;
`endif
          end
          else if(!loaded || !drained) status<=8'h27;
          else active<=0;
        end
      end
    end
  end
`ifndef SYNTHESIS
  always @(posedge clk) if(rst_n) begin
    if(m_rsp && used==0) $fatal(1,"memory reply without owner");
    if(used>4 || (push && used==4 && !pop)) $fatal(1,"ICB owner FIFO overflow");
    if(launch && active) $fatal(1,"launch while active");
    if(issue && !load_valid && read && !x_available) $fatal(1,"premature X read");
`ifdef FC1_STREAM24
    if(issue && !load_valid && read && address<32'ha0005000 &&
       {1'b0,address[11:8]}>=released) $fatal(1,"X stripe not acknowledged");
`endif
  end
`endif
endmodule
