# Speech Commands V2 语音数据与实验划分

[项目导读](../02_项目导读/README.md) · [v2 语音验证](../v2/validation_real_speech_20261102/README.md) · [Stream72 语音验证](../soc/stream72/README.md#5-语音样本与定点精度验证)

这里的 V2 是语音数据集的版本号。仓库中的 `v2/` 则指第二版独立计算核。后续 v4 系列和 Stream72 也使用这套语音数据，各自保存量化参数和误差结果。

在仓库根目录运行[下载脚本](../v2/py/download_speech_commands.py)。以下目录保存原始压缩包、官方划分清单和验证集 WAV，Git 忽略约 2.43 GB 的本地数据。

```bash
python3 -B v2/py/download_speech_commands.py --out datasets/speech_commands_v0.02
```

脚本解出验证集，将下载大小、MD5、SHA-256 和文件数写入 `download.json`。静音样本使用 16,000 点全零波形。Stream72 的构建示例把同一数据集放在 `build/commands`，运行 `accuracy.py` 时将 `--data` 指向实际下载目录。

| 对象 | 保存位置 |
|:---|:---|
| v2 导出的原始定点矩阵 | [v2/vec/real_speech/](../v2/vec/real_speech/README.md) |
| v4.3 四路码流的样本选择和误差 | [v4.3/results/](../v4.3/results/README.md) |
| Stream72 的 600 条输入、12 项性能任务与写回检查 | [analysis/stream72/](../analysis/stream72/README.md) |
