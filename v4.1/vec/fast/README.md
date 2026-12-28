# v4.1 · 14 组 Block8 数据的文件布局

[v4.1 向量](../README.md) · [原始矩阵](../../../v2/vec/README.md) · [校验清单](../../py/fast_manifest.json) · [逐组记录](../../results/workloads.json)

每个组名在 `workloads.json` 中对应六个数，按原始 INT16、无损差分、Block8 的顺序，每种格式依次列出 12 项总周期和输出写入字数。Block8 的每项输出固定为 6,752 个字。比较同一输入的两种编码时，优先核对实际传输字与解码后的矩阵。

两套固定输入分别见 [base](base/README.md) 与 [worst](worst/README.md)。其余 12 组见下表。

base 为合成压力集。12 个 class 目录各取一个类别代表样本。worst 是按历史浮点误差逐层选择的调试集。每套有 12 层，每层包含 x、w、b、acc、y、wire、decoded 七个文件，另有一份 12 项饱和计数，共 85 个文件。x/w/b 是实际输入。acc 是 40 位精确累加，y 是转换输出块前保留的 int16，wire 是 6,752 个物理字，decoded 是从输出块恢复的 int16。逐项定义见[软件接口](../../integration/README.md)。

- [class_00](class_00/README.md) · _silence_
- [class_01](class_01/README.md) · _unknown_
- [class_02](class_02/README.md) · yes
- [class_03](class_03/README.md) · no
- [class_04](class_04/README.md) · up
- [class_05](class_05/README.md) · down
- [class_06](class_06/README.md) · left
- [class_07](class_07/README.md) · right
- [class_08](class_08/README.md) · on
- [class_09](class_09/README.md) · off
- [class_10](class_10/README.md) · stop
- [class_11](class_11/README.md) · go
- [base](base/README.md) · 合成矩阵
- [worst](worst/README.md) · v4 配对集
