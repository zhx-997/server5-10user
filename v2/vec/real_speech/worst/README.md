# v2 · worst 逐层选样与独立期望值

[13 组输入](../README.md) · [选样报告](../../../validation_real_speech_20261102/report.json) · [矩阵日志](../../../validation_real_speech_20261102/logs/worst_tb_kwt_system.log)

第 7、8、11 层分别使用样本 287、15、88，其余层使用样本 0。这里的 `worst` 按原始数值误差逐层选择。复核某层输入时，使用该层的样本号定位源矩阵。

层号 0—11 对应 manifest 样本 ID：`[0, 0, 0, 0, 0, 0, 0, 287, 15, 0, 0, 88]`。

`layerNN_x/w/b.hex` 是 DUT 的实际输入；`y.hex` 是输出比较值，`acc.hex` 是完整 40 位累加比较值，二者不作为 DUT 输出驱动。`matrix_sat.hex` 是各层预期饱和计数。低索引 int16 放入 32 位字的低半字。所有导出矩阵经过原 numeric_model.py 独立核对。

每层 X 3168 字、W 8192 字、b 256 字、Y 12672 字、acc 25344 个。上层 report.json 给出浮点误差；rtl_results.json 记录实际仿真。
