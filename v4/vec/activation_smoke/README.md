# v4 · 无损编码前的模型激活样例

[v4 向量](../README.md) · [原始激活](../../../v2/vec/activation_smoke/README.md) · [紧凑结果解码](../../py/codec.py)

这里保存固定模型在静音和合成音调样例上的中间激活与软件误差报告，用来检查特征提取到 Dense1 的取点是否正确。每层使用本层自己的 X/W/b。`rtl/` 中是第一个样例的硬件输入和黄金值。[导出文件](rtl/README.md) · [真实语音代表集](../real_speech/README.md)
