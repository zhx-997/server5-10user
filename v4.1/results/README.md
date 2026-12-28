# v4.1 · Block8 精度、吞吐量与时序记录

[v4.1 总览](../README.md) · [对照表](../RESULTS.md) · [服务器记录](../SERVER_RESULTS.md)

[accuracy.json](accuracy.json) 汇总验证集误差，[accuracy_cases.json](accuracy_cases.json) 列出各样本结果，[accuracy_provenance.json](accuracy_provenance.json) 对应样本来源。和 v4 比较写回量时使用 [functional.json](functional.json)，和 [v4.2](../../v4.2/results/README.md) 比较数值误差时使用相同样本和层号。

[functional.json](functional.json) 保存 12 层 XSim 周期、源/日志 SHA、与 v4 的成对基线。[workloads.json](workloads.json) 每行依次为原始、无损差分、Block8 三种格式的 12 任务 NICE 总周期及总写数。[ppa.json](ppa.json) 含同一网表的面积、角、建立保持余量和违例数。[gate.json](gate.json) 含 SS/FF 两次完整矩阵的 SDF、运行日志、网表身份和实际事务数。

[accuracy.json](accuracy.json) 记录新格式相对原模型的 NRMSE。[accuracy_cases.json](accuracy_cases.json) 提供 600×12 个独立值。[accuracy_provenance.json](accuracy_provenance.json) 固定样本、程序和来源。[driver.json](driver.json) 记录 C 编解码与实际内存双方验证。[rv32.json](rv32.json) 固定驱动编译结果。[报告](../RESULTS.md)
