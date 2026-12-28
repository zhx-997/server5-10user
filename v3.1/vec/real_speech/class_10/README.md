# v3.1 · class_10 关键词 stop

[v3 基线](../../../../v3/vec/real_speech/class_10/README.md) · [v3.1 预取验证](../../../releases/verification.json) · [v4 无损写回](../../../../v4/vec/real_speech/class_10/README.md)

层 0 到 11 的源样本 ID 为 `[10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10]`。每个层号都有 X、W、b 三个输入文件和 Y、acc 两个独立期望文件。matrix_sat.hex 给出十二层各自的饱和计数。该目录用同一个代表样本的十二层激活。

每层预期写回 12672 个 32 位字，对应 99×256 个 int16。用系统 TB 对照全部写回字、40 位累加值和事务数。样本 ID 是软件验证集索引。[其它类别及命令](../README.md)
