# KWT-1 加速器内部优化：ICB 主机应答直通（消除 HOLD_RSP 等待拍）

## 1. 结论

在 `kwt43_icb_master.sv` 中把应答交付路径由“先锁存到 `HOLD_RSP` 再交给消费者”改为“消费者就绪时同拍直通交付”，端口、状态编码与外部协议保持原版。在 p7 流式矩阵行为仿真（`tb_profile_matrix.sv`，与主线 `tb_streamed_matrix.sv` 同激励、同存储模型、同 12 层向量 `v4.3/vec/streams/worst`）中，基线与优化两组各 12 层全部输出 `STREAM_MATRIX_PASS layers=12 words=58547 blocked_cycles=881`：

| 条件 | 基线（p7/rtl/kwt43_icb_master.sv） | 优化（experiments/rtl/kwt43_icb_master.sv） | 变化 |
|---|---|---|---|
| 单在途 ICB 延迟对照（`tb/tb_icb_latency.sv`，256 笔，从机命令握手后一拍返回） | `accept_to_last_return=769 steady_cycles=768`（3 周期/笔） | `accept_to_last_return=513 steady_cycles=512`（2 周期/笔） | 每笔少 1 周期，稳态吞吐 +50% |
| `tb_icb_turnover.sv`（同拍零延迟从机，64 笔） | `ICB_TURNOVER_PASS transfers=64 cycles=129` | `ICB_TURNOVER_PASS transfers=64 cycles=129` | 无变化 |
| `tb_icb_registered.sv`（随机反压、错误、复位） | `ICB_REGISTERED_PASS completed=2000 aborted=2 zero=1000 delayed=1001` | `ICB_REGISTERED_PASS completed=2000 aborted=2 zero=1000 delayed=1001` | 通过，计数逐项一致 |
| `uvm/tb_kwt43_icb_selfcheck.sv` | `ICB_SELFCHECK_PASS completed=600 aborted=2 immediate_rsp=300 delayed_rsp=301 cmd_stalls=107 ret_stalls=1703 error_returns=296` | `ICB_SELFCHECK_PASS completed=600 aborted=2 immediate_rsp=300 delayed_rsp=301 cmd_stalls=83 ret_stalls=1325 error_returns=296` | 通过，命令阻塞拍数 107→83，返回阻塞拍数 1703→1325 |
| 12 层流式矩阵合计（12 层逐层配对） | 总周期 482778，核心周期 416251 | 总周期 400972，核心周期 334574 | 总周期减少 81806（-16.94%），核心周期减少 81677（-19.62%） |

逐层降幅：总周期 -16.02% 至 -18.60%，核心周期 -18.40% 至 -21.51%，见第 5.2 节完整表。收益来源：主循环中每一笔 ICB 事务（X 读、W 读、Y 写）在从机返回应答后，基线都要额外占用一个 `HOLD_RSP` 周期才能把 `ret_valid` 交给 reader/writer；优化后消费者（`ret_ready`）在应答到达当拍即可完成握手，成功时下一笔请求同拍被接收进入 `SEND`，因此每个依赖 ICB 返回的等待链少 1 个周期。矩阵测试平台中从机为行为模型：`ack<=load`（装载写应答延后一拍）、读返回 `rsp<=fire`（读命令握手后一拍返回），因此读、写事务都命中该等待拍。

## 2. 瓶颈分析（基于 RTL 阅读与实测）

- **计算核与 ICB 供给链**：`kwt43_compute.sv` 为 8 行 × 16 列共 128 个 `kwt43_dot`，每 tile 发 64 个 k 点（`rd_en` 连续 64 拍），13 个 tile（k=0..63 共 832 拍）后 99 行结果经 5 级流水尾部提交。layer 0 基线核心周期 33510，纯计算发射约 10816 拍，其余时间花在等待 reader 解压供给、写回和状态切换。`kwt43_core.sv` 中 `mem_valid=rv||wv`，读与写共用一条单在途 ICB；reader 四子流轮转取数，writer 四路 Rice 编码后写回。基线 layer 0 中 `next`（预取下一组）13954 拍 + `prev`（写回上一组）12915 拍占核心周期约 80%，两者都在等待 ICB 事务完成；优化后分别降到 11443 与 10340 拍（合计减少 5086 拍），与总周期减少 6416 拍方向一致。这说明当前矩阵运行中可压缩的主要是 ICB 应答交接的固定等待拍，乘法器阵列与 SRAM 宏时钟相位未改。
- **SRAM/双缓冲**：`kwt43_xram.sv`（8×1024×16）、`kwt43_wram.sv`（两页各 16×128×16）、`kwt43_yram.sv`（两页 128×16）在 p7 中为下降沿寄存请求、上升沿采样返回；本次未改其结构与时钟相位，沿用主线已有的双缓冲预取/写回重叠。
- **功耗**：本次只减少每笔事务的等待周期，未增加寄存器位宽。整机功耗与门级翻转未测量；`results/acceptance.json` 中 `synthesis.execution_status=not_started`、`soc_dc_execution_authorized_now=false`，不引用任何推算功耗数字。

## 3. 优化设计

文件：`experiments/rtl/kwt43_icb_master.sv`（可直接替换 `soc/p7/rtl/kwt43_icb_master.sv`）；补丁：`experiments/kwt43_icb_master.patch`（`git diff --no-index` 生成，路径前缀为 `a/soc/p7/...` 与 `b/soc/p7/experiments/...`）。

端口、状态编码、复位行为均保持原版。改动三处：

1. 新增 `wire direct=response&&ret_ready;`。`response=rsp_valid&&rsp_ready`，即从机应答握手当拍且消费者同拍就绪。
2. `ret_valid = rst_n && (state==HOLD_RSP || direct)`，`ret_rdata`/`ret_err` 在直通拍取 `rsp_rdata`/`rsp_err`，否则取锁存寄存器。`ret_valid` 只在消费者已就绪时随应答同拍有效，未就绪时仍由 `HOLD_RSP` 寄存交付，因此不引入组合环路；`tb_icb_registered.sv` 对 `stalled_return` 的逐拍稳定性检查通过，`zero=1000 delayed=1001` 与原版逐项一致。
3. `req_ready = rst_n && (state==EMPTY || retiring || (direct&&!rsp_err))`：仅当直通交付且无错误时同拍接收下一笔请求，下一拍直接进入 `SEND`；`retiring`（原版 `HOLD_RSP` 成功退休）保持不变。状态机 `SEND`/`WAIT_RSP` 在 `response` 时转入 `direct ? (accept?SEND:EMPTY) : HOLD_RSP`。

错误与反压处理：直通路径要求 `ret_ready` 已就绪且无 `rsp_err`，错误应答仍进入 `HOLD_RSP` 并由原逻辑禁止接收下一笔；消费者未就绪时保持原版寄存交付时序。`tb_icb_registered.sv` 与 `tb_kwt43_icb_selfcheck.sv` 覆盖随机反压、错误返回、复位中止（`aborted=2`、`error_returns=296`）并全部通过。

## 4. 代价与未覆盖项

- 组合路径：`rsp_valid/rsp_err` 经 `direct` 到 `ret_valid`、`req_ready`，以及 `ret_rdata` 的 32 位二选一，新增一级 2:1 mux 与 `rsp_valid&&rsp_ready&&ret_ready` 逻辑，处于 ICB 响应到消费者、以及响应到请求接收的同拍路径上。150 MHz 时序未做综合或静态时序分析验证（未运行 DC，主流程暂停综合），集成前需在原有约束下检查该路径；未降低频率、未放宽约束、未修改期望。
- 已实测：ICB 单元级（registered、turnover、latency、UVM selfcheck 的 Icarus 自检）与 12 层流式矩阵行为仿真（见第 5 节）。频率、面积、整机功耗、门级 SDF 均未测量。
- 未改动：主线 `rtl/`、`tb/`、`results/`、`work/`、`matrix_rerun*`、`uvm/` 与 v4.3 原件；全部新增写入位于 `experiments/`。主线 12 层矩阵仿真进程未受干扰，期间完成并输出 `STREAM_MATRIX_PASS layers=12 words=58547 blocked_cycles=881`（`work/matrix_rerun_20261224.log`）。

## 5. 实测记录

全部实验在 `experiments/` 下进行，工具为工程自带 Icarus Verilog（`kwt-eda/tools/iverilog/bin/iverilog.exe`、`vvp.exe`），编译中间文件置于 `experiments/tmp/`（已加入忽略清单）。

### 5.1 单元级

- 基线 `tb_icb_latency`：`ICB_LATENCY_PASS transfers=256 accept_to_last_return=769 steady_cycles=768`
- 优化 `tb_icb_latency`：`ICB_LATENCY_PASS transfers=256 accept_to_last_return=513 steady_cycles=512`
- 基线 `tb_icb_turnover`：`ICB_TURNOVER_PASS transfers=64 cycles=129`；优化：`ICB_TURNOVER_PASS transfers=64 cycles=129`
- 基线 `tb_icb_registered`：`ICB_REGISTERED_PASS completed=2000 aborted=2 zero=1000 delayed=1001`；优化：同
- 基线 `tb_kwt43_icb_selfcheck`：`ICB_SELFCHECK_PASS completed=600 aborted=2 immediate_rsp=300 delayed_rsp=301 cmd_stalls=107 ret_stalls=1703 error_returns=296`
- 优化 `tb_kwt43_icb_selfcheck`：`ICB_SELFCHECK_PASS completed=600 aborted=2 immediate_rsp=300 delayed_rsp=301 cmd_stalls=83 ret_stalls=1325 error_returns=296`

### 5.2 12 层流式矩阵（`tb/tb_profile_matrix.sv`，`+VEC_DIR=kwt-eda/v4.3/vec/streams/worst`）

`tb_profile_matrix.sv` 由 `soc/p7/tb/tb_streamed_matrix.sv` 复制后仅增加状态计数打印与 `+MAX_LAYERS` 选项，激励、装载任务、读前写检查、保护字检查与 `STREAM_MATRIX_PASS layers=12 words=58547` 判定不变。两组日志各 49 行（12 层 × 4 行 + 末行通过标记），无错误或失败行。

基线日志：`results/profile_base_full.log`；优化日志：`results/profile_opt_full.log`。逐层对照（由 `summarize_profiles.py` 从两份日志解析，`MATRIX` 行 reads/writes 逐层一致）：

| layer | 基线 cycles | 优化 cycles | 总周期变化 | 基线 core_cycles | 优化 core_cycles | 核心周期变化 |
|---|---|---|---|---|---|---|
| 0 | 38061 | 31645 | -16.86% | 33510 | 27102 | -19.12% |
| 1 | 36385 | 30417 | -16.40% | 31509 | 25552 | -18.91% |
| 2 | 37720 | 31677 | -16.02% | 32778 | 26746 | -18.40% |
| 3 | 38189 | 32004 | -16.20% | 33133 | 26959 | -18.63% |
| 4 | 38227 | 31728 | -17.00% | 33603 | 27115 | -19.31% |
| 5 | 36635 | 30435 | -16.92% | 31972 | 25783 | -19.36% |
| 6 | 37321 | 31088 | -16.70% | 31911 | 25689 | -19.50% |
| 7 | 41528 | 34399 | -17.17% | 34834 | 27716 | -20.43% |
| 8 | 41810 | 34558 | -17.35% | 35017 | 27776 | -20.68% |
| 9 | 39646 | 33219 | -16.21% | 33564 | 27148 | -19.12% |
| 10 | 43404 | 35967 | -17.13% | 37892 | 30466 | -19.60% |
| 11 | 53852 | 43835 | -18.60% | 46528 | 36522 | -21.51% |
| 合计 | 482778 | 400972 | -16.94% | 416251 | 334574 | -19.62% |

12 层合计总周期减少 81806（-16.94%），核心周期减少 81677（-19.62%）。两组均输出 `STREAM_MATRIX_PASS layers=12 words=58547 blocked_cycles=881`，每层 `STREAM_LOAD` 的 `data_words`、`progress_writes=17` 与 `MATRIX` 的 reads/writes 逐层一致（layer0 reads=6021 writes=4522，layer11 reads=7913 writes=7309）。`blocked_cycles=881` 为测试平台对 `dut.valid && blocked`（面板释放模块忙时 ICB 命令被反压）的计数，两组相同；测试平台在 layer 0 主动等待一次该反压以检查恢复。

（layer 0 基线/优化日志亦见 `results/profile_base.log` 与 `results/profile_opt_layer0.log`。）
