# 验证记录与对照实验

[Stream24 的测试与复算](stream24/README.md) · [hhaxi Q128 复现及相同输入的比较](refs/q128/README.md)

[仓库首页](../README.md) · [输入的生成与校验](../reference/README.md) · [RTL 仿真](../soc/stream72/README.md#4-rtl-仿真与组件测试) · [综合与时序](../physical/README.md)

[stream72/](stream72/README.md) 保存本工程的逐层记录、汇总文件和复算程序。[refs/](refs/README.md) 保存 MGPR 和 KWT-Stream-Engine 的独立复现结果。三个工程对“一项任务”的定义不同，涉及吞吐量时需同时给出任务范围与计时起点。

| 要核对的问题 | 逐项依据 | 汇总与解释 |
|:---|:---|:---|
| 提前取数和同周期写应答各节省多少时间 | [cycles.csv](stream72/cycles.csv) · [commit.csv](stream72/commit.csv) | [第 0 层的四组时序](stream72/README.md#取数顺序与写应答) |
| 定点计算与浮点网络相差多少 | [样本顺序](../reference/accuracy_provenance.json) · [误差定义](../reference/py/precision_metrics.py) | [accuracy.json](stream72/accuracy.json) 记录误差平方和、参考值平方和及元素数，[precision.py](stream72/precision.py) 据此复算 |
| 两种写应答是否逐项改善 | [整机仿真与逐字核对](stream72/speech_rtl.py) · [配对比较](stream72/compare_speech.py) | [paired.json](stream72/paired.json) 汇总 600 条输入、每条 12 层的周期与传输量 |
| 阵列规模如何影响吞吐、能耗与面积 | [主配置门级记录](stream72/gate.csv) · [引脚活动覆盖](stream72/pin_coverage.json) | [arrays.json](stream72/arrays.json) 比较三种阵列和两组对照，[power.json](stream72/power.json) 展开默认配置的功耗明细 |
| 整机布线后时序是否满足约束 | [整机检查程序](stream72/chip.py) · [时钟与 I/O 约束](../physical/stream72/soc.sdc) | [chip.json](stream72/chip.json) 按物理设计阶段记录结果，关键路径见[时序分析](../physical/stream72/README.md#1-时钟约束与关键路径) |

## 两项外部对照

- [MGPR](refs/README.md#33-相同浮点输入下的定点误差与装载量) 与 Stream72 使用相同的 12 组 FC1 浮点输入、权重和偏置，可比较定点误差及装载量。两版的整机启动时刻在各自的记录中单列。
- [KWT-Stream-Engine](refs/README.md#2-kwt-stream-engine-的装载进度控制) 的整机任务覆盖完整的 12 层编码器。总线测试另行检查最后一笔写应答与装载完成通知的顺序。

仅复算已发布的数据时，使用[三条检查命令](stream72/README.md#复核已有记录)。需要重建网表和门级活动时，按[物理设计流程](../physical/stream72/README.md#3-综合与物理实现流程)生成对应文件。
