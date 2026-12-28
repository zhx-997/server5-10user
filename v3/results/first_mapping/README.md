# v3 · 首次映射的候选网表

[v3 结果目录](../README.md) · [初次映射](ppa.json) · [最终映射](../ppa.json) · [修复阶段](../../history/README.md)

此轮用分段累加替代 40 位反馈，数值自检通过。5 ns 的慢角建立和保持余量均非负，但仍有 9 条 SS 和 8 条 FF 电气违例，因此当时没有判为 200 MHz 达标。

[functional.json](functional.json) 保存同阶段功能结果。`kwt_dot64.sv.snapshot` 和 `kwt_mac8.sv.snapshot` 保留调整 `busy` 信号前的源码。最终 v3 的输入由 [rtl.f](../../rtl.f) 列出。
