# v3 · 从首次映射到五单元修复

| 阶段 | 路径或材料 | 状态 |
|---|---|---|
| 初版分段累加 | [first_mapping](../results/first_mapping/README.md) | 功能通过，SS 和 FF 分别有 9 条和 8 条电气违例 |
| 调整无接收端的 `busy` 信号后重新映射 | [RTL 说明](../rtl/README.md) | 消除 8 条空载违例，SS 仍有 4 条约 39 ps 的建立违例及 1 处最大电容违例 |
| 五单元修复 | [qualified200](../implementation/qualified200/README.md) | 完整核心在 200 MHz 下的 SS 和 FF 报告均为零违例 |

旧试验目录保留原取证路径。日常从 `v3/` 运行；除非追查某个失败或复核原始路径，无需进入旧目录。[初版摘要](../results/first_mapping/ppa.json) · [正式鉴定](../results/ppa.json)
