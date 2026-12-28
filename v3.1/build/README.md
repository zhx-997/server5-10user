# v3.1 · 权重预取实验的构建目录

[v3.1 总览](../README.md) · [试验 A 与 B](../history/README.md) · [公开结果](../results/README.md)

核对正常任务的总周期时使用 `final_worst` 对应的逐层数据。检查另一页尚未装满时如何继续读取，参见[预取时序](../ARCHITECTURE.md)。

本地 final_base、final_worst、panel_stress、panel_swap_large 为 XSim 各自的日志、编译库和 results.json。服务器 manual 放 VCS 编译、功能运行和日常 STA，ppa 按源码及综合参数指纹保存 DC/PrimeTime 实验。Git 保留本页和 results/ 的公开摘要。[手动操作](../SERVER_GUIDE.md)
