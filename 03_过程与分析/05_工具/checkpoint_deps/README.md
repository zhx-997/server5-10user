# v1、v2 · 模型参数读取依赖

[运行环境索引](../README.md) · [v2 的参数导出程序](../../../v2/py/export_weights.py) · [权重与偏置](../../../v2/vec/weights/README.md)

早期导出程序通过 `--reader-deps` 指向此处的 `tensorflow_checkpoint_reader` 及其依赖，读取指定检查点的张量。完整模型推理和各层激活提取另用 [TensorFlow 2.4 环境](../tf24_env/README.md)。参数名称、形状与数值范围见 [format.json](../../../v2/vec/weights/format.json)。
