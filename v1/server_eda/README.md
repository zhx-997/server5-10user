# v1 · 服务器功能仿真与布局前时序

[v1 总览](../README.md) · [运行手册](../SERVER_GUIDE.md) · [服务器记录](../SERVER_RESULTS.md) · [fix1 修复](../REVISION_FIX1.md)

v1 的服务器文档对应三个阶段。早期 [RESULTS.md](RESULTS.md) 记录首次实现及保持时间问题。fix1 的 `v1_reset` 修复使用相同的 RTL，跨工具结果见[实现报告](../../vm_eda/REPORT.md)。2026 年 11 月 2 日的 [SERVER_RESULTS.md](../SERVER_RESULTS.md) 对应当前版本根目录的 [Makefile](../Makefile)。

## 脚本与运行结果

| 环节 | 入口 | 结果与判据 |
|:---|:---|:---|
| 编译与 RTL 验证 | [easy.py](easy.py) · [测试台](../tb/README.md) | 算术、ICB 和 12 层矩阵，模型激活测试单列 |
| 综合 | [manual_synth.tcl](manual_synth.tcl) | 分别检查 dot64 与包含 SRAM 宏的 NICE 核 |
| 约束与时序 | [manual_sta.tcl](manual_sta.tcl) · [constraints.tcl](constraints.tcl) | PrimeTime 对 SS、FF 各取最大和最小路径，同时检查转换时间、负载及约束覆盖 |
| 动态时序 | [tb_dot64_gate.sv](tb_dot64_gate.sv) · [tb_core_all_gate.sv](tb_core_all_gate.sv) | 单元测试检查 32 个点积，完整核心按层选择，汇总时覆盖第 0 至 11 层 |
| 运行检查 | [run_checks.py](run_checks.py) · [wave_dump.sv](wave_dump.sv) | 同时核对进程退出码、通过标记、致命错误和时序违例，按需导出限时段波形 |

## 工艺与约束

服务器使用 SMIC40 HVT 标准单元和 RAMSP128X16、RAMSP1024X16 的工艺模型。150 MHz 对应周期 6.666667 ns，时钟不确定度 0.100 ns，输入输出最大和最小外部延迟为 1.000 ns 和 0.100 ns，输入转换时间 0.100 ns。负载按库中反相器输入电容的四倍设置。实际参考引脚和单位见相应报告。

初次实验还包含独立 SRAM 的 1,186 次比较和带气泡、背压的点积测试。SRAM 仿真模型与 Liberty 静态时序分别核对。虚拟机 GPDK045 的物理测量只覆盖 [dot64](../../vm_eda/results/v1/README.md)。服务器网表、波形和完整日志的存放范围见[实现目录](../implementation/README.md)与[构建目录](../build/README.md)。
