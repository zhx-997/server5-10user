# v1 · KWT-1 第一线性层权重与偏置

[v1 向量](../README.md) · [参数导出](../../py/export_weights.py) · [转换记录](format.json)

第 0 至 11 层各有一个 NPZ 文件，命名为 `layer00.npz` 至 `layer11.npz`。每层保存 64 × 256 个权重和 256 个偏置的浮点原值与定点编码。W 为有符号 16 位、16 位小数，b 为有符号 32 位、27 位小数。

`format.json` 记录模型校验值、变量名、数值范围和饱和计数。[激活导出程序](../../py/capture_activations.py)逐元素核对参数。v2 保留了[同一组权重](../../../v2/vec/weights/README.md)。
