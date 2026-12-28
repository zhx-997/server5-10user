# v1 · 固定输入与整数参考值

[v1 总览](../README.md) · [数值模型](../py/numeric_model.py) · [测试台](../tb/README.md) · [v2 向量](../../v2/vec/README.md)

v1 的 159 个数据文件在 v2 中沿用。固定输入与模型激活使用相同的整数格式，矩阵来源见 [vectors.json](vectors.json) 和 [activation_smoke/](activation_smoke/README.md)。

| 路径/模式 | 数据含义 | 用法 |
|---|---|---|
| quant_acc/y/sat.hex | 单独量化的输入、舍入/饱和期望 | arithmetic TB |
| dot_x/w/b/acc/y/sat.hex | 64 项点积及完整精度/输出期望 | arithmetic TB |
| layer00…11_x/w/b/y/acc.hex | 十二套完整矩阵，x/w/y 每行 32 位装两个 int16，b32，acc40 | system/overlap TB；不是 12 个编码器完整推理 |
| matrix_sat.hex | 各层预期输出饱和计数 | 检查数值路径一致 |
| vectors.json | 生成配置/尺寸等元数据 | 核对生成身份 |
| [weights](weights/README.md) | checkpoint 第一 Dense 参数与转换记录 | 金模/导出一致性 |
| [activation_smoke](activation_smoke/README.md) | 静音/合成音调的原模型捕获 | 流程检查，不能替代真实验证集 |

低半字优先时，第一个元素占总线字的 `[15:0]`。将写回半字解释为有符号 INT16，再除以 2,048 得到实数。对照 v2 时使用同名矩阵和同一层号。
