# v1 · 静音与合成音调的模型检查

[v1 向量](../README.md) · [模型导出程序](../../py/capture_activations.py) · [两条输入的结果](report.json)

用静音和 440 Hz 合成音调检查特征提取及各层 FC1 输入的提取位置。两条输入的最大逐层汇总 NRMSE 约为 0.0522%。重放各层得到的分类输出与原模型调用一致。

每个 `layerNN_first.npz` 保存第一个样本的浮点输入与参考输出、整数 Y 和完整累加值。[rtl/](rtl/README.md) 也只导出该条静音样本。
