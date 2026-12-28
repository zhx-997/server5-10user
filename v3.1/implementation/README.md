# v3.1 · 四级乘法与双页预取的映射实现

[v3.1 总览](../README.md) · [网表与清单](rebuilt/README.md) · [最终时序](../results/ppa.json)

本版的工艺测量对应[试验 B](../history/README.md)。试验 A 用于核对仅增加预取时的功能和周期，上一版 `qualified200` 的测量见 [v3](../../v3/implementation/README.md)。

本版从 v3.1 的 rtl.f 在实际 SMIC40 库重新映射。服务器 [rebuilt](rebuilt/README.md) 下的 manifest.json 记录 RTL 和每个映射文件的 SHA。快照只在目标 200 MHz 两角及面积门槛通过后安装。如果 RTL、SDC、ECO 配方或文件哈希变化，make timing 会拒绝使用旧证据。[实测摘要](../RESULTS.md)
