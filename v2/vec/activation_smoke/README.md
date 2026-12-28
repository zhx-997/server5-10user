# v2 · 模型激活与静音样例

[v2 向量](../README.md) · [两条输入的记录](report.json) · [静音的 RTL 文件](rtl/README.md)

本目录沿用 [v1 的两条检查样本](../../../v1/vec/activation_smoke/README.md)。静音和 440 Hz 合成音调的最大逐层汇总 NRMSE 约为 0.0522%。每层的 `layerNN_first.npz` 保留静音输入对应的浮点激活、浮点参考、整数输出和完整累加值。

语音验证使用另一套输入。600 条输入的数值检查见[语音报告](../../validation_real_speech_20261102/README.md)，其中选出的 13 组硬件数据见 [real_speech/](../real_speech/README.md)。
