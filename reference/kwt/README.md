# KWT-1 浮点模型与预训练权重

[数值参考](../README.md) · [逐层矩阵](../raw/README.md) · [模型论文](../../docs/模型论文.pdf) · [上游许可](LICENSE.txt)

模型来自 [Arm 的 Keyword Transformer 仓库](https://github.com/ARM-software/keyword-transformer/tree/237e4097afd4f6851e0b82f0a8d65c2dfe8eae30)，对应提交 `237e4097`。本目录保留 Speech Commands V2 十二分类实验所用的 KWT-1 检查点、模型定义和语音预处理代码。数据位置由[精度程序](../../soc/stream72/accuracy.py)的 `--data` 参数指定，配置中的训练、数据和日志目录留空。

## FC1 的矩阵尺寸

上游 README 的预训练模型表将 KWT-1 的 `mlp-dim` 列为 128。本工程采用的[检查点配置](models_data_v2_12_labels/kwt1/flags.json)中，`d_model` 为 64，`mlp_dim` 为 256。逐层读取 `best_weights` 后，12 层 FC1 的权重形状均为 **64 × 256**，偏置长度均为 **256**，与[赛题任务 2](../../docs/requirements.md#1-stream72-的实现与赛题要求)一致。

| 核对内容 | 文件与方法 |
|:---|:---|
| 语音特征 | [预处理代码](kws_streaming/data/input_data.py)按 16 kHz 处理 1 秒语音，模型配置为 98 帧、每帧 40 个系数 |
| 输入行数 | [模型定义](kws_streaming/models/kws_transformer.py)采用时间维注意力。98 个时间位置加 1 个分类标记，得到 99 行 |
| 权重来源 | [检查点目录](models_data_v2_12_labels/kwt1/)中 `best_weights.index` 和 `best_weights.data-00000-of-00001` 配套使用，校验值见[参数导出记录](../raw/weights/format.json) |
| 逐层一致性 | [accuracy.py](../../soc/stream72/accuracy.py)从每个编码器的 `ffn.layers[0]` 取出权重和偏置，与 [layer00.npz 至 layer11.npz](../raw/weights/) 中的 `w_float`、`b_float` 逐元素比较 |

每层的输入取自该层注意力之后第一次归一化的输出。精度实验分别计算各层的 FC1，样本选择和运行环境见[语音样本与定点精度验证](../../soc/stream72/README.md#5-语音样本与定点精度验证)。
