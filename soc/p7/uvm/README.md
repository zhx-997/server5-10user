# P7 · ICB 组件验证与 UVM 覆盖率

[P7 整机工程](../README.md) · [ICB 主接口](../rtl/kwt43_icb_master.sv) · [组件记录](../results/local_component_checks.txt) · [整机日志](../results/xcelium_soc_20261224.log)

## 范围与结论

[UVM 日志](../results/xcelium_uvm_20261224.log)记录 P7 的 `kwt_icb_test`。Xcelium 20.03-s001 与 UVM 1.2 在 2026 年 12 月 24 日执行了 200 笔接收事务，195 笔返回，5 笔因复位中止。日志另列 `issued=199 responses=196 cmd_stalls=72 ret_stalls=646`。UVM 的警告、错误与致命错误计数均为 0，功能覆盖率为 96.88%。

同次运行报告 `DPIEXP/IMPDLL`，未生成隐式 `_sv_export.so`。[最小 DPI 探针](../results/xcelium_dpi_probe_20261224.log)复现了该诊断。因此保留组件功能与覆盖率记录，工具进程零退出验收仍未完成。P7 的两次启动和 12 层输出另由[整机测试台](../tb/tb_soc_boot.sv)检查。

Icarus Verilog 11.0 执行了下列三个 SystemVerilog 自检测试，结果与 UVM 覆盖率分开记录。

| 测试 | 对象 | 实际结果 |
| --- | --- | --- |
| `tb_kwt43_icb_selfcheck.sv` | p7 `kwt43_icb_master` 与测试从端 | `ICB_SELFCHECK_PASS completed=600 aborted=2 immediate_rsp=300 delayed_rsp=301 cmd_stalls=107 ret_stalls=1703 error_returns=296` |
| `tb_kwt43_core_ctrl_selfcheck.sv` | p7 `kwt43_core` 配置检查与错误状态路径 | `CORE_CTRL_SELFCHECK_PASS cases=4 bus_requests=0`（非法层号 status=4、X 未对齐 status=1、X/W 重叠 status=1、Y 越界 status=1） |
| `tb_kwt43_core_selfcheck.sv` | p7 `kwt43_core` 与仓库 v4.3 辅助运算模块 | `CORE_SELFCHECK_PASS reads=14348 writes=23312 weight_reads=9046 y_writes=23312`（正常层 0、错误响应、复位恢复、最终写回四项全部通过，详见下文） |

## UVM 文件

- `kwt_icb_if.sv`：`kwt_icb_if` 接口（`drv_cb` 在下降沿驱动、`mon_cb` 在上升沿采样）与 `kwt_icb_assertions` 断言模块（命令载荷稳定、返回载荷稳定、命令字长、空闲静默、复位静默、单命令）。
- `kwt_icb_uvm_pkg.sv`：`kwt_icb_item` 事务、`kwt_icb_cycle` 周期快照、`kwt_icb_monitor`、`kwt_icb_scoreboard`（逐拍检查命令/返回载荷在反压期间稳定、请求到命令到返回的逐位匹配、错误位与数据逐位比较、复位中止计数与事务守恒）、`kwt_icb_sequencer`、`kwt_icb_driver`（随机请求与复位注入）、`kwt_icb_coverage`（读写、错误、命令反压、返回反压、复位、空闲及交叉覆盖）、`kwt_icb_agent`、`kwt_icb_env`。
- `kwt_icb_test_pkg.sv`：`kwt_icb_rand_seq` 随机序列与 `kwt_icb_test` 测试。
- `tb_kwt43_icb_uvm.sv`：UVM 顶层，实例化 `kwt43_icb_master`、随机 ready/valid 响应从端与断言模块，调用 `run_test("kwt_icb_test")`。

UVM 的 `kwt_icb_scoreboard` 期望值由请求和响应握手的实际采样产生，逐位比较返回的 `ret_err` 与 `ret_rdata`，不读取 DUT 内部信号。`kwt43_core` 的随机等待、错误响应、复位恢复、提前权重读取、最终写回与 Y 逐位金值由 Icarus 自检测试实际执行；对应的 UVM 序列与核心记分板尚未在本机编译运行。

## 运行记录

工作目录为仓库根目录，临时文件放在 `kwt-eda/soc/p7/uvm/build/tmp`：

```powershell
$env:TMP=(Resolve-Path kwt-eda/soc/p7/uvm/build/tmp).Path
$env:TEMP=$env:TMP
& kwt-eda/tools/iverilog/bin/iverilog.exe -g2012 -I kwt-eda/soc/p7/rtl -s tb_kwt43_icb_selfcheck `
  -o kwt-eda/soc/p7/uvm/build/tb_kwt43_icb_selfcheck.vvp kwt-eda/soc/p7/uvm/tb_kwt43_icb_selfcheck.sv `
  kwt-eda/soc/p7/rtl/kwt43_icb_master.sv
& kwt-eda/tools/iverilog/bin/vvp.exe kwt-eda/soc/p7/uvm/build/tb_kwt43_icb_selfcheck.vvp
```

核心自检编译时，p7 `rtl/` 缺少 `kwt43_compute.sv`、`kwt43_unpack.sv`、`kwt43_dot.sv`、`kwt_rice_pack.sv`、`kwt_quantize.sv`、`kwt_sp_ram.sv`，测试从仓库已有 `kwt-eda/v4.3/rtl/` 与 `kwt-eda/v4.3/tb/kwt_sram_sim.sv` 引用这些模块，未修改任何 RTL：

```powershell
& kwt-eda/tools/iverilog/bin/iverilog.exe -g2012 -I kwt-eda/v4.3/rtl -s tb_kwt43_core_selfcheck `
  -o kwt-eda/soc/p7/uvm/build/tb_kwt43_core_selfcheck.vvp `
  kwt-eda/soc/p7/uvm/tb_kwt43_core_selfcheck.sv `
  kwt-eda/soc/p7/rtl/kwt43_core.sv kwt-eda/soc/p7/rtl/kwt43_reader.sv kwt-eda/soc/p7/rtl/kwt43_writer.sv `
  kwt-eda/soc/p7/rtl/kwt43_xram.sv kwt-eda/soc/p7/rtl/kwt43_wram.sv kwt-eda/soc/p7/rtl/kwt43_yram.sv `
  kwt-eda/soc/p7/rtl/kwt_mul16_pipe.sv `
  kwt-eda/v4.3/rtl/kwt43_compute.sv kwt-eda/v4.3/rtl/kwt43_unpack.sv kwt-eda/v4.3/rtl/kwt43_dot.sv `
  kwt-eda/v4.3/rtl/kwt_rice_pack.sv kwt-eda/v4.3/rtl/kwt_quantize.sv kwt-eda/v4.3/rtl/kwt_sp_ram.sv `
  kwt-eda/v4.3/tb/kwt_sram_sim.sv
& kwt-eda/tools/iverilog/bin/vvp.exe kwt-eda/soc/p7/uvm/build/tb_kwt43_core_selfcheck.vvp
```

`tb_kwt43_core_selfcheck.sv` 的覆盖内容：正常层 0 任务在随机 `mem_ready`、随机返回延迟下运行，核对读请求数 `0x1c03`、写请求数 `0x2d88`、权重读取与 X 读取非零、所有读写返回均与请求配平、Y 区 16384 个字与 `layer00_wire.hex` 逐位比较；对 X 基地址返回 `ret_err` 时核对 `status=2`；任务执行 37 拍后复位并重新运行核对 Y 逐位正确；最终核对写返回计数等于写请求计数。`v4.3/vec/streams/base/reads.hex` 的层 0 数值 `0x1c0b` 包含 NICE 封装读取 8 个描述符字，直接驱动 `kwt43_core` 时总线读请求为 `0x1c0b - 8 = 0x1c03`（实测 7171），写请求为 `0x2d88`（实测 11656）。

核心自检实际运行输出（Icarus vvp，输出见 `logs/core_selfcheck_run.log`）：

```text
CORE_NORMAL_PASS reads=7171 writes=11656 weight_reads=4523 x_reads=2392
CORE_ERROR_RESPONSE_PASS status=2
CORE_RESET_RECOVERY_PASS
CORE_SELFCHECK_PASS reads=14348 writes=23312 weight_reads=9046 y_writes=23312
```

## UVM 复现命令

Icarus Verilog 不提供 UVM 类库与完整 SystemVerilog 类/约束/covergroup 支持。UVM 用例需在装有 Xcelium 或 VCS 且设置 `UVM_HOME` 的环境运行。以下命令在仓库根目录执行，输出目录使用独立的仿真工作目录：

```sh
xrun -64bit -sv -uvmhome "$UVM_HOME" -timescale 1ns/1ps -coverage functional \
  soc/p7/rtl/kwt43_icb_master.sv \
  soc/p7/uvm/kwt_icb_if.sv \
  soc/p7/uvm/kwt_icb_uvm_pkg.sv \
  soc/p7/uvm/kwt_icb_test_pkg.sv \
  soc/p7/uvm/tb_kwt43_icb_uvm.sv \
  -top tb_kwt43_icb_uvm +UVM_VERBOSITY=UVM_LOW -l uvm.log
```

该命令为 2026-12-24 实际运行命令的仓库路径形式。Xcelium 报告 DPI 共享库诊断时，需检查仿真器安装的 DPI 编译配置；项目 UVM 源码不声明 DPI 导出，最小 SystemVerilog 导出探针已独立复现。
