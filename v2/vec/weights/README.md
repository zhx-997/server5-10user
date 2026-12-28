# v2 · 多版共用的 FC1 参数

[v2 向量](../README.md) · [转换记录](format.json) · [浮点与定点导出](../../py/export_weights.py)

每个 `layerNN.npz` 对应一层的 FC1。权重矩阵为 64 × 256，偏置有 256 项。浮点参数与 [v1](../../../v1/vec/weights/README.md) 一致，定点权重为 INT16/F16，偏置为 INT32/F27。层号标明参数来源，送入测试台的是相应层导出的十六进制数据。

[v4.3](../../../v4.3/py/README.md) 读取对应的原始定点数据组织码流。[Stream72 的精度程序](../../../soc/stream72/accuracy.py)还会将本目录的浮点权重、偏置与加载后的原模型逐项比较。
