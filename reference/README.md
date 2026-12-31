# KWT-1 数值参考与测试输入

[Stream24 的快速复现](../soc/stream24/README.md#复现实验)使用 [stream24_inputs.npz](stream24_inputs.npz)。其中 `x_f11` 按层号存下 12 张 99×64 的输入矩阵，数据类型为小端有符号 16 位整数，除以 2048 还原实数。输入来自 [mgpr_audio.py](../analysis/refs/mgpr_audio.py) 导出的同一组浮点操作数。[replay.py](../soc/stream24/replay.py) 使用逐层权重、偏置和量化参数生成新码流与输出。原始语音的完整评估仍使用下方的数据集流程。

使用逐列尺度时，[stream24_scales.npy](stream24_scales.npy) 保存 12 层各 256 个无符号字节。主机用这个表转换权重与偏置，并对读回的 14 位有符号结果逐列还原。若表中第 `i` 层、第 `j` 列字节为 `c`，对应实数为 `Y / (1024 - 2c)`。固定 F10 格式仍然统一除以 1024。两种格式的数值转换不能混用。[尺度表生成程序](../soc/stream24/column_scales.py)

[仓库首页](../README.md) · [模型论文](../docs/模型论文.pdf) · [整机仿真](../soc/stream72/README.md#4-rtl-仿真与组件测试) · [精度与性能记录](../analysis/stream72/README.md)

## 两组输入

固定向量用于核对 RTL 和门级仿真的逐层结果。语音验证从原始录音开始，重新计算 KWT-1 的浮点输出，再检查定点误差。两组输入共用[逐层量化参数](py/profile42.json)，准备方法和统计范围各不相同。

| 复现内容 | 输入 | 生成程序与结果 |
|:---|:---|:---|
| 固定向量 | [原始矩阵与参数](raw/README.md)及 [952 个文件的校验清单](py/vector_manifest.json) | [scalar_vectors.py](py/scalar_vectors.py) 在 `build/streams/` 生成 14 组、共 1,400 个文件，逐项核对[预期校验值](py/stream_manifest.json) |
| 语音精度 | [KWT-1 权重](kwt/models_data_v2_12_labels/kwt1/)与 Speech Commands V2 验证集 | [accuracy.py](../soc/stream72/accuracy.py) 按[样本顺序](accuracy_provenance.json)重建 600 条输入的浮点参考和定点结果，另导出 12 项整机任务 |

### 固定向量

在仓库根目录执行，无需安装 TensorFlow 或下载语音。

```bash
python3 -B reference/py/scalar_vectors.py
```

`raw/` 根目录下的逐层文件对应 `base`。[real_speech/](raw/real_speech/) 下有 12 个类别组和 `worst`。每组执行 12 层，常用的 24 项固定任务依次读取 `worst`、`base`。成功时最后一行以 `STREAM VECTORS PASS 1400` 开头。

以第 0 层为例，整机测试台读取 `layer00_x.hex`、`layer00_w.hex`、`layer00_b.hex` 和 `layer00_y.hex`。前三个文件提供输入、权重和偏置，最后一个给出应写回的 12,672 个字。每个字的低 16 位对应先写的元素。其余文件用于检查累加值、码流和分组长度。

### 语音样本

[下载程序](py/download_speech_commands.py)检查 Speech Commands V2 压缩包长度与校验值，按官方清单提取验证集。运行命令和模型环境见[语音样本与定点精度验证](../soc/stream72/README.md#5-语音样本与定点精度验证)。样本由 550 条不同录音和 50 条全零静音组成，静音每条 16,000 点。

[KWT-1 模型与检查点](kwt/README.md)提供浮点参考。[weights/](raw/weights/) 中的逐层参数来自同一检查点。精度程序核对 162 个模型张量，随后将 12 层的权重和偏置与导出值逐一比较。

## 从浮点输入到写回字

1. [numeric_model.py](py/numeric_model.py) 对浮点数定标，并独立检查舍入和饱和结果。
2. [rice.py](py/rice.py) 执行定点矩阵运算，[streams43.py](py/streams43.py) 组织四路输入和权重码流。文件名中的数字保留了算法的[版本来源](../docs/README.md#仓库来源与演进)。
3. [vector_io.py](py/vector_io.py) 将两个 INT16 结果拼为一个 32 位字，供[整机测试台](../soc/stream72/tb/stream_tb.sv)逐字比较。
4. [accuracy.py](../soc/stream72/accuracy.py) 按层汇总误差平方和、参考值平方和与元素数。[误差函数](py/precision_metrics.py)用这三项计算归一化均方根误差（NRMSE），[精度检查](../analysis/stream72/precision.py)从报告独立复算。
