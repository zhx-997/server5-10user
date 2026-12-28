# v3 · 八列点积的权重与偏置

[v3 向量](../README.md) · [v2 参数原件](../../../v2/vec/weights/README.md) · [校验清单](../../py/vector_manifest.json)

`layer00.npz` 到 `layer11.npz` 分别保存一个编码器层 Dense1 的 W[64,256] 和 b[256] 的浮点/定点数据。`format.json` 记录参数身份、数值范围及饱和计数。工作格式为 W int16/F16、b int32/F27。这里供权重审计和导出；硬件实际从共享内存读取对应的 W/b 字。[运行向量](../README.md)
