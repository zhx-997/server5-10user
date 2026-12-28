# v3 · worst 分段累加对照组

[v2 原始矩阵](../../../../v2/vec/real_speech/worst/README.md) · [本版 XSim 记录](../../../results/xsim_worst/README.md) · [v3.1 预取对照](../../../../v3.1/vec/real_speech/worst/README.md)

层 0 到 11 的源样本 ID 为 `[0, 0, 0, 0, 0, 0, 0, 287, 15, 0, 0, 88]`。每个层号都有 X、W、b 三个输入文件和 Y、acc 两个独立期望文件。matrix_sat.hex 给出十二层各自的饱和计数。各层按数值误差单独选择，所以这组向量可以由多段语音组合而成。

每层预期写回 12672 个 32 位字，对应 99×256 个 int16。用系统 TB 对照全部写回字、40 位累加值和事务数。样本 ID 是软件验证集索引。[其它类别及命令](../README.md)
