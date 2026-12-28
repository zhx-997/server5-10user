# v4.1 · 三行八列 Dense1 与 Block8 格式

[上一版 v4](../v4/README.md) · [下一版 v4.2](../v4.2/README.md) · [技术文档表](../docs/README.md)

v4.1 沿用 v4 的三行八列阵列，通过描述符区分原始 INT16、无损差分和 Block8 三种格式。[接口文档](integration/README.md)说明字节布局，[数值模型](py/README.md)说明共享指数和尾数如何取值，[测试台](tb/README.md)核对三种模式及其切换。

比较输出格式时，查[同一等待模型下的结果](RESULTS.md)。比较 v4.1 与 v4.2 的误差时，查[逐层精度记录](results/accuracy.json)和 [v4.2 的分层定点方案](../v4.2/ARCHITECTURE.md)。[服务器记录](SERVER_RESULTS.md)另列各频点的布局前时序。

## 独立核的测试条件

布局前时序分析中，双角均通过的最高测试点为 205 MHz，210 MHz 的慢角出现建立违例。本版报告选取 200 MHz 作为保守工作点。完整核心映射面积为 0.340720 mm²，较 v4 增加 6.55%。[八个频点与余量](RESULTS.md)

独立核从接收 NICE 指令开始计时，计入描述符读取、操作数装载、矩阵计算和末笔写应答。固定 12 项任务采用 Block8 时共用 **1,127,815 个周期**，比本版设计目标 1,200,000 个周期少 72,185 个周期。按赛题统一的 150 MHz 折合 1,596.01 项/秒。[复现命令](SERVER_GUIDE.md)

v4.1 从 v4 的三行八列阵列继续开发。保留原始定点输出和 v4 的无损差分输出，增加格式 0x00010002。新格式用每组一个指数和八位有符号尾数减少总线流量。新格式有量化误差，自选 600 条验证语音的最大逐层 NRMSE 是 **1.32842%**，最差单样本单层 **1.61337%**。v4 的历史整数格式对应 **0.03891%** 最大逐层 NRMSE。比赛要求每个性能任务独立满足 3%。[准确度记录](results/accuracy.json) · [赛题印刷页 10–11](../01_核心参考/赛题介绍_原文.txt)

| 目录 / 材料 | 使用方式 |
|---|---|
| [架构](ARCHITECTURE.md) · [rtl](rtl/README.md) | 读数、计算、输出编码、临界路径的调整 |
| [integration](integration/README.md) · [py](py/README.md) | 描述符、三种格式、C 编码与解码、准确度复现 |
| [tb](tb/README.md) · [vec](vec/README.md) | 总线压力、完整矩阵、14 组数据与可独立重建的黄金值 |
| [server_eda](server_eda/README.md) · [服务器验收](SERVER_RESULTS.md) | VCS、DC、PT、SDF 及日常 make |
| [results](results/README.md) · [packages](packages/README.md) · [releases](releases/README.md) | 数值证据、五个分类包和校验清单 |
| [history](history/README.md) · [reports](reports/README.md) · [implementation](implementation/README.md) · [build](build/README.md) | 实验记录、服务器私有工艺结果、本地产物 |
