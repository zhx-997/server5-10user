# v4.1 · 三种传输格式的工艺实现

[v4.1 总览](../README.md) · [映射清单](rebuilt/README.md) · [频点与时序](../results/ppa.json)

本版在 [v4](../../v4/implementation/README.md) 的基础上加入 Block8，三种模式共用一份网表。模式切换由 [tb_kwt_modes.sv](../tb/tb_kwt_modes.sv) 检查。

正式网表位于服务器个人目录的 [rebuilt](rebuilt/README.md)。标准单元、SRAM 库、映射网表和 SDF 不随公开 Git 复制。实际同一网表的身份、面积和频点见 [ppa.json](../results/ppa.json)。
