# v4.3 · 四路码流与整机输入

[v4.3 总览](../README.md) · [组别与槽位](streams/README.md) · [生成程序](../py/scalar_vectors.py) · [文件校验清单](../py/stream_manifest.json)

在仓库根目录运行 `python3 -B v4.3/py/scalar_vectors.py`，从 [v2 的 952 个原始文件](../../v2/vec/README.md)重建 1,400 个十六进制文件。预生成数据随 [vectors.zip](../packages/vectors.zip) 分发。各子目录的说明对应展开后的数据布局。

`base` 用于合成压力测试，12 个 `class_NN` 组各对应一条代表输入，`worst` 沿用 v2 逐层选样。每组包含 12 项 FC1 计算。v4.3 与 [P7](../../soc/p7/README.md) 按实际压缩字数写回，[Stream72](../../soc/stream72/README.md) 使用相同的固定输入，但直接写回完整的 INT16 矩阵。
