# v2 · class_00 静音

[类别索引](../README.md) · [逐项误差](../../../validation_real_speech_20261102/predictions.json) · [XSim 记录](../../../validation_real_speech_20261102/logs/class_00_results.json)

样本 0 使用 16,000 点全零输入。12 层 FC1 中，最大单项 NRMSE 为 0.059147%，出现在第 6 层。每层按本层的 X、W、b 计算，核对 Y 与 40 位累加值。

[worst 组](../worst/README.md)中有 9 层也取自样本 0。对照后续分段累加实现见 [v3 静音组](../../../../v3/vec/real_speech/class_00/README.md)。
