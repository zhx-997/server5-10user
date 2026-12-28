# v3.1 · 核心调度与频率测量

[v3.1 总览](../README.md) · [结果解读](../RESULTS.md) · [服务器记录](../SERVER_RESULTS.md)

查权重预取与乘法流水各自的影响，读 [functional.json](functional.json) 并对照[试验 A、B](../history/README.md)。查四级乘法的最终时序，读 [ppa.json](ppa.json)。与 v4 比较时，使用 [v4 按指令握手复测的记录](../../v4/results/functional.json)。

- [functional.json](functional.json) 含 v3、仅预取及最终版本 12 层分项周期、RTL 和 TB 哈希、本地测试通过行以及两种页压力配置的实测计数。同一频率吞吐比取总周期的倒数比。
- [ppa.json](ppa.json) 记录本版实际 ASIC 映射的指标与频点。映射用较紧的优化周期，各验证频点对同一网表独立建立约束。详细库文件、DDC、网表与 SDF 保留在服务器个人目录。
- [验收结论](../SERVER_RESULTS.md) 和 [版本对比](../RESULTS.md) 区分功能、时序、吞吐和整机范围。
