# v2 · 三级乘法流水与相邻行重叠

[上一版 v1](../v1/README.md) · [v1 与 v2 对照](REPORT_V1_V2.md) · [下一版 v3](../v3/README.md) · [技术文档表](../docs/README.md)

v2 沿用 v1 的八列并行、15 块局部 SRAM、定点格式和 NICE 描述符。变化集中在三级精确乘法和相邻行的计算、写回重叠。固定等待测试台上，12 次 NICE 任务的周期数比 v1 减少 20.2065%。[架构说明](ARCHITECTURE_V2.md)解释变化原因，[实现规格](implementation_spec.md)列出数值、地址和错误处理。

## 工程目录

| 目录 | 本版内容 | 与其他版本的关系 |
|:---|:---|:---|
| [rtl/](rtl/README.md) · [integration/](integration/README.md) | 算术流水、行调度、NICE 包装和 RV32 驱动 | 由 [rtl.f](rtl.f) 确定本版编译文件。v3 在其基础上改动累加反馈 |
| [tb/](tb/README.md) · [sim.f](sim.f) | 乘法边界、行重叠、矩阵、异常和复位 | 58 项异常测试与基本算术、总线测试分别统计 |
| [py/](py/README.md) · [vec/](vec/README.md) | 浮点激活、定点输入、参考输出和运行脚本 | v3、v3.1、v4 按清单使用这些矩阵，v4.1 至 v4.3 从这里生成各版码流 |
| [server_eda/](server_eda/README.md) · [Makefile](Makefile) | 服务器仿真、综合及静态时序 | [服务器操作](SERVER_GUIDE.md)与[服务器实测](SERVER_RESULTS.md)对应 |

## 三类验证记录

- **固定向量。** [validation.md](validation.md) 记录功能验证，[REPORT_V1_V2.md](REPORT_V1_V2.md) 比较两版在同一测试台上的结果。
- **语音输入。** [语音验证报告](validation_real_speech_20261102/README.md)中的 600 条输入用于逐层数值检查，最大逐层 NRMSE 为 0.03891237%。另选 12 个代表组和一个逐层选样组，各执行 29 项 RTL 测试，合计 377 项。
- **实现修复。** [REVISION_FIX1.md](REVISION_FIX1.md) 记录 v2_eco5 修复。[跨工具报告](../vm_eda/REPORT.md)区分服务器完整核与虚拟机点积单元。原版和 fix1 的[冻结包](../releases/README.md)分别保留。

在配置好 XSim 的环境中，从仓库根目录执行 `python v2/py/run_xsim.py --tag learn --tops tb_kwt_arithmetic`。完整流程和运行产物分别见 [run.sh](run.sh)、[build/](build/README.md) 和 [reports/](reports/README.md)。

## 实现与交付目录

- [06_xcelium/](06_xcelium/README.md) 启动 RTL 功能测试，[implementation/](implementation/README.md) 说明工艺网表的修订关系。
- [releases/](releases/README.md) 对应原始整包与 fix1，[packages/](packages/README.md) 说明分类打包方式。
- [dist/](dist/README.md) 是早期打包脚本的输出位置，[history/](history/README.md) 说明旧工程与修订记录的位置。
