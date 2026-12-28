# v1、v2 · 原模型回放环境

[运行环境索引](../README.md) · [基础解释器](../python_runtimes/README.md) · [依赖版本](../../../v2/requirements-tf24.txt)

早期环境使用 Python 3.8、TensorFlow 2.4.0、TensorFlow Addons 0.12.1 和 NumPy 1.19.5。`pyvenv.cfg` 与原安装位置有关。复现实验时按本版依赖配置解释器。

[capture_activations.py](../../../v2/py/capture_activations.py) 提取两条模型检查样本，[qualify_real_speech.py](../../../v2/py/qualify_real_speech.py) 执行 v2 的批量语音验证。Stream72 对应的程序为 [accuracy.py](../../../soc/stream72/accuracy.py)。
