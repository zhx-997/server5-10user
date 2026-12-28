# v2 · 服务器验证、两版对照与时序修复

[v2 总览](../README.md) · [运行手册](../SERVER_GUIDE.md) · [服务器记录](../SERVER_RESULTS.md) · [v1 对照](../REPORT_V1_V2.md)

本目录保留 v2 的流程脚本及早期 [RESULTS.md](RESULTS.md)。v2 初次映射、复位路径修复和 `v2_eco5` 对应不同网表。[fix1 说明](../REVISION_FIX1.md)列出修复内容。2026 年 11 月 2 日的服务器记录按[版本根 Makefile](../Makefile)中的目标组织。

## 测试与文件

| 环节 | 入口 | 核查对象 |
|:---|:---|:---|
| 日常运行 | [easy.py](easy.py) | 编译、功能检查、双角时序、逐层门级测试、波形与汇总 |
| 接口及流水 | [binding.py](binding.py) · [测试台](../tb/README.md) | E203 配置头与 NICE 包装、三级乘法、行重叠、错误恢复 |
| 同条件比较 | [benchmark.py](benchmark.py) | 对 v1、v2 使用同一个测试台，固定 `wait_count=2` |
| 综合与修复 | [manual_synth.tcl](manual_synth.tcl) · [reset_repair.tcl](reset_repair.tcl) · [cap_eco5.tcl](cap_eco5.tcl) | 区分初始映射、复位短路径和电容修复 |
| 最终约束 | [manual_sta.tcl](manual_sta.tcl) · [constraints.tcl](constraints.tcl) | 针对相同网表重建原始约束，检查建立、保持、恢复、移除及电气限制 |
| SDF 回标 | [点积](tb_dot64_gate.sv) · [单层核心](tb_core_gate.sv) · [逐层核心](tb_core_all_gate.sv) | 逐项核对结果，保留 SDF 注释及仿真器违例记录 |

## 结果的适用范围

目标周期 6.666667 ns，时钟不确定度 0.100 ns，输入和输出最大、最小延迟分别为 1.000 和 0.100 ns，输入转换时间 0.100 ns，输出负载 0.002852 pF。综合阶段的保持裕量与复位最小延迟用于优化，最终 PrimeTime 报告按原始约束核算。

早期门级测试在上升沿后 1 ns 改变输入，1 ps 精度下实际周期为 6.666 ns。验收同时检查退出码、功能通过标记、时序违例及 SDF 错误和警告。虚拟机侧的同步对照见 [v2 点积和 RTL 记录](../../vm_eda/results/v2/README.md)。
