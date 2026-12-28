# v1 至 v4.3 的架构决策记录

[过程资料总览](../README.md) · [版本对照](../../README.md#版本对照) · [各版测量](../../analysis/README.md)

[架构设计.md](架构设计.md) 按设计阶段记录备选方案、取舍和预计代价。以下文档给出各阶段实际实现及其测量依据。

| 设计问题 | 对应文档 |
|:---|:---|
| 乘法流水与相邻行写回 | [v1 与 v2 对比报告](../../v2/REPORT_V1_V2.md) |
| 分段进位、权重预取和乘法末级 | [v3 实现](../../v3/rtl/README.md) · [v3.1 分项实验](../../v3.1/history/README.md) |
| 写回字数与数值误差 | [v4 无损输出](../../v4/RESULTS.md) · [v4.1 Block8](../../v4.1/RESULTS.md) · [v4.2 分层定点](../../v4.2/RESULTS.md) |
| 四路码流与公共存储控制器 | [v4.3 结构](../../v4.3/ARCHITECTURE.md) · [同条件复测](../../v4.3/results/README.md) |

[2026 年 11 月 4 日的逐项核查](20261104_v43要求核查.json)对应当时的 v4.3 独立核。后续处理器集成和赛时提交资料分别见 [soc/](../../soc/README.md) 与 [docs/archive/](../../docs/archive/README.md)。
