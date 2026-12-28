# v2 · 语音验证的 13 组原始定点矩阵

[向量总览](../README.md) · [600 条输入的数值报告](../../validation_real_speech_20261102/README.md) · [13 组 RTL 结果](../../validation_real_speech_20261102/rtl_results.json)

每个 `class_NN` 目录选用一条代表输入，保存这条输入经过原模型时第 0 至 11 层各自的 FC1 操作数。每层分别计算，X 来自该层对应的归一化输出。[worst](worst/README.md) 逐层选取误差较大的样本，因此同一组内可以出现多个样本号。

| 类别 00–03 | 类别 04–07 | 类别 08–11 |
|:---|:---|:---|
| [00 · 静音](class_00/README.md) | [04 · up](class_04/README.md) | [08 · on](class_08/README.md) |
| [01 · 未知词](class_01/README.md) | [05 · down](class_05/README.md) | [09 · off](class_09/README.md) |
| [02 · yes](class_02/README.md) | [06 · left](class_06/README.md) | [10 · stop](class_10/README.md) |
| [03 · no](class_03/README.md) | [07 · right](class_07/README.md) | [11 · go](class_11/README.md) |

每组包含 12 层各 5 个文件，另有 `matrix_sat.hex`，合计 61 个。X、W、b 输入测试电路，Y 与 acc 供测试台比较。每组 29 项测试含异常与恢复检查。按类对照后续版本时，使用同一目录名和层号。

### 同一组输入在后续版本中的位置

[v3](../../../v3/vec/real_speech/README.md)、[v3.1](../../../v3.1/vec/real_speech/README.md) 和 [v4](../../../v4/vec/real_speech/README.md) 按文件校验值引用原始矩阵。后续三版分别生成 [Block8](../../../v4.1/vec/fast/README.md)、[分层定点](../../../v4.2/vec/precision/README.md) 和[四路码流](../../../v4.3/vec/streams/README.md)。这些版本还把合成输入 `base` 单列为第 14 组。
