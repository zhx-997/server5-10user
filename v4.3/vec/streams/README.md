# v4.3 · 14 组四路码流

[v4.3 向量](../README.md) · [格式](../../integration/README.md) · [逐层记录](../../results/workloads.json) · [四种总线模型](../../tb/README.md)

下表按输入组汇总 12 层。两列周期取自相同向量，分别对应 `tb_kwt_streams` 的同步 RAM 模型和 `tb_kwt_wait` 的随机等待模型。公共 E203 SRAM 控制器的测试另存于 [extra.json](../../results/extra.json)。

| 输入组 | 同步 RAM 周期 | 随机等待周期 | 输出写入字数 |
|:---|---:|---:|---:|
| [base](base/README.md) | 233,358 | 1,412,000 | 128,364 |
| [00 · 静音](class_00/README.md) | 191,876 | 869,102 | 57,086 |
| [01 · 未知词](class_01/README.md) | 197,302 | 957,694 | 62,749 |
| [02 · yes](class_02/README.md) | 196,613 | 937,770 | 60,102 |
| [03 · no](class_03/README.md) | 196,944 | 946,190 | 61,059 |
| [04 · up](class_04/README.md) | 197,885 | 977,691 | 65,572 |
| [05 · down](class_05/README.md) | 197,287 | 952,205 | 61,800 |
| [06 · left](class_06/README.md) | 197,687 | 952,951 | 61,644 |
| [07 · right](class_07/README.md) | 197,961 | 961,305 | 62,549 |
| [08 · on](class_08/README.md) | 196,833 | 942,671 | 60,689 |
| [09 · off](class_09/README.md) | 197,252 | 951,446 | 61,767 |
| [10 · stop](class_10/README.md) | 197,303 | 954,954 | 62,150 |
| [11 · go](class_11/README.md) | 196,870 | 943,374 | 60,718 |
| [worst](worst/README.md) | 193,356 | 890,836 | 58,547 |

## 文件与槽位

每个子目录包含 12 层，每层 x/w/b/acc/y/wire/decoded/groups 八个文件，另有 matrix_sat/params/reads/writes 四个逐层文件，合计每组 100 个 hex。

- x/w：外部物理槽，分别 4,096/16,384 个 32 位字。
- b：256 个 32 位偏置；acc：25,344 个 40 位独立累加金值。
- y：Rice 输出量化之前的 int16；decoded：最终解码后用于精度对照的 int16，均两元素/字。
- wire：16,384 字输出窗口，未用字保持 0x5a5aa5a5，不能全部覆盖。
- groups：64 个输出子流实际写字数；reads/writes 是真实事务计数预期，不是预留槽大小。
