# v2 · 原始矩阵与跨版本向量来源

[v2 总览](../README.md) · [数值模型](../py/README.md) · [语音组索引](real_speech/README.md) · [验证报告](../validation_real_speech_20261102/README.md)

本目录沿用 [v1](../../v1/vec/README.md) 的 159 个数据文件，另有 13 组语音输入，每组 61 个文件。合计 952 个数据文件，供 v3 至 v4.3 的向量脚本核对。下表列出原始数据，后续各版的编码文件由本版矩阵生成。

| 路径/模式 | 数据含义 | 用法 |
|---|---|---|
| quant_acc/y/sat.hex | 单独量化的输入、舍入/饱和期望 | arithmetic TB |
| dot_x/w/b/acc/y/sat.hex | 64 项点积及完整精度/输出期望 | arithmetic TB |
| layer00…11_x/w/b/y/acc.hex | 十二套完整矩阵，x/w/y 每行 32 位装两个 int16，b32，acc40 | system/overlap TB；不是 12 个编码器完整推理 |
| matrix_sat.hex | 各层预期输出饱和计数 | 检查数值路径一致 |
| vectors.json | 生成配置/尺寸等元数据 | 核对生成身份 |
| [weights](weights/README.md) | checkpoint 第一 Dense 参数与转换记录 | 金模/导出一致性 |
| [activation_smoke](activation_smoke/README.md) | 静音/合成音调的原模型捕获 | 流程检查，不能替代真实验证集 |

低半字优先时，第一个元素占总线字的 `[15:0]`。F11 输出按有符号 INT16 除以 2,048 还原。

## 各版本的数据布局

| 目录 | 同一份输入在该版中的用途 |
|:---|:---|
| [v3](../../v3/vec/README.md) · [v3.1](../../v3.1/vec/README.md) · [v4](../../v4/vec/README.md) | 核对相同的 952 个原始文件。v4 另检查无损编码后的结果 |
| [v4.1/vec/fast](../../v4.1/vec/fast/README.md) | 生成 Block8 传输字和解码矩阵，每组 85 个文件 |
| [v4.2/vec/precision](../../v4.2/vec/precision/README.md) | 生成单路残差码流，记录每组字数，每组 100 个文件 |
| [v4.3/vec/streams](../../v4.3/vec/streams/README.md) | 四路输入和权重码流，每组 100 个文件。P7 与 Stream72 的写回格式见[整机版本表](../../soc/README.md) |
