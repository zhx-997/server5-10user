# v4.2 · 14 组分层定点向量

[v4.2 向量](../README.md) · [C 接口与格式](../../integration/README.md) · [逐组记录](../../results/workloads.json) · [下一版四路码流](../../../v4.3/vec/streams/README.md)

下表取 `workloads.json` 的 `tb_kwt_precision` 项。每行对应一组输入的 12 项任务，读写量以 32 位字计。`worst` 按 v2 误差选样，实际写入量最大的是合成组 `base`。

| 输入组 | 读请求 | 输出写入 | 总周期 |
|:---|---:|---:|---:|
| [base](base/README.md) | 84,390 | 127,775 | 1,409,906 |
| [00 · 静音](class_00/README.md) | 70,941 | 56,491 | 865,736 |
| [01 · 未知词](class_01/README.md) | 79,333 | 62,181 | 952,828 |
| [02 · yes](class_02/README.md) | 78,095 | 59,522 | 929,321 |
| [03 · no](class_03/README.md) | 78,825 | 60,485 | 939,043 |
| [04 · up](class_04/README.md) | 80,060 | 64,992 | 975,114 |
| [05 · down](class_05/README.md) | 79,144 | 61,219 | 945,859 |
| [06 · left](class_06/README.md) | 79,055 | 61,075 | 944,358 |
| [07 · right](class_07/README.md) | 79,388 | 61,978 | 951,617 |
| [08 · on](class_08/README.md) | 78,758 | 60,119 | 936,449 |
| [09 · off](class_09/README.md) | 79,120 | 61,183 | 945,768 |
| [10 · stop](class_10/README.md) | 79,257 | 61,559 | 948,071 |
| [11 · go](class_11/README.md) | 78,667 | 60,148 | 935,408 |
| [worst](worst/README.md) | 72,892 | 57,962 | 887,349 |

## 文件与计数

每组 100 个文件。每层的 `x,w,b` 是物理输入，`acc` 是 40 位原始和，`y` 是首次 int16 量化，`decoded` 是从 Y 有线格式解码后的预期矩阵，`wire` 包括 32 个完整槽和未用字的哨兵，`groups` 是逐组有效字数。组级 `reads,writes,params,matrix_sat` 各含 12 项。所有 1,400 个文件的字节级哈希见 [清单](../../py/precision_manifest.json)。
