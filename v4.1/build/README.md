# v4.1 · Block8 构建目录

[v4.1 总览](../README.md) · [向量格式](../vec/fast/README.md) · [三格式测试](../tb/README.md)

本版将 RTL 的写回字导出后交给软件解码。查编码一致性见 [driver.json](../results/driver.json)，查模型误差见 [accuracy.json](../results/accuracy.json)。

本地 trial/alt/legacy 等目录为 XSim 执行记录，immediate 导出 12 张真实 ICB 内存，speech 保存原模型回放。服务器 manual、ppa、gate_sample 分别保存 VCS、DC/PT 和 SDF 执行文件。私有工具中间产物不进入 Git。可公开读数在 [results](../results/README.md)。
