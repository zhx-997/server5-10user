# 原始矩阵与固定测试组

[数值参考](../README.md) · [模型与检查点](../kwt/README.md) · [生成程序](../py/scalar_vectors.py) · [整机测试](../../soc/stream72/README.md#42-完整任务与错误检测)

本目录保存打包前的矩阵、定点运算期望值和参数来源。顶层文件与 [weights/](weights/)、[activation_smoke/](activation_smoke/) 合计 159 个数据文件。[real_speech/](real_speech/) 有 13 组输入，每组 61 个文件。合计 952 个，逐文件校验值见[原始数据清单](../py/vector_manifest.json)。

## 固定任务的分组

| 生成后的组名 | 取数位置 | 选择方法 |
|:---|:---|:---|
| `base` | 本目录下的 `layerNN_*.hex` | 使用合成输入和指定检查点的参数，种子和各层饱和次数见 [vectors.json](vectors.json) |
| `class_00` 至 `class_11` | [real_speech/](real_speech/) 中的同名目录 | 每类选一条输入，分别保存模型 12 层的 FC1 操作数，序号见[标签文件](../kwt/models_data_v2_12_labels/kwt1/labels.txt) |
| `worst` | [real_speech/worst/](real_speech/worst/) | 按原始定点误差逐层选样。第 7、8、11 层依次使用样本 287、15、88，其余层使用样本 0 |

常用的 24 项任务由 `worst` 和 `base` 各 12 层组成。记录中的第 0 层至第 11 层对应文件名的 `00` 至 `11`。`worst` 中各层可以来自不同录音，因此整组周期表示完成 12 次 FC1 任务的时间。

## 从矩阵到测试台

以 [worst 第 0 层](real_speech/worst/)为例，`layer00_x.hex` 是 99 × 64 的输入，`layer00_w.hex` 是 64 × 256 的权重，`layer00_b.hex` 含 256 个偏置。`layer00_acc.hex` 和 `layer00_y.hex` 分别保存原始计算的 40 位累加值和 16 位输出，`matrix_sat.hex` 保存各层饱和次数。

[向量生成程序](../py/scalar_vectors.py)按[逐层参数](../py/profile42.json)处理矩阵，再将输入和权重编码为四路码流。[测试台](../../soc/stream72/tb/stream_tb.sv)读取 `build/streams/worst/` 中的同名文件。原始文件与生成文件的名字相同，编码格式不同。
