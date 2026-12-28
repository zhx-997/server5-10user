# v2 · 数值模型、语音输入导出与 RTL 对照

[v2 总览](../README.md) · [固定向量](../vec/README.md) · [语音验证](../validation_real_speech_20261102/README.md) · [数据集](../../datasets/README.md)

v2 与 [v1](../../v1/py/README.md) 共用数值格式。本版增加语音数据下载、模型中间激活提取和批量 RTL 对照。后续各版通过校验清单复用这里导出的矩阵，再按各自的传输格式生成输入。

| 文件 | 输入 → 输出 | 使用边界 |
|---|---|---|
| numeric_model.py | 编码 X/W/b → int64 软件累加、RNE、int16 Y、饱和计数 | 独立整数金模；RTL 必须逐位相同；不用 TensorFlow |
| export_weights.py | 指定 best_weights → 12 套 Dense1 W/b NPZ + format.json | 检查 checkpoint SHA 和 shape；不训练、不改原权重 |
| make_vectors.py | 现有参数 + 测试数据 → ../vec/*.hex | 会写固定向量目录；平时仿真不需要运行 |
| capture_activations.py | 原模型 + smoke/真实 WAV manifest → report.json、首样本 12 层 RTL HEX | 统计全部样本但只导出首样本；split 合法性需独立确认 |
| download_speech_commands.py | Google 原始 V2 压缩包 → SHA/MD5、原划分表、9981 条验证 WAV | 训练/测试音频不解出；原始包保留在 Git 忽略的数据目录 |
| run_model_python.py | 脚本参数 → 相邻 Python3.8 + TF2.4 进程 | 修复目录迁移后的运行入口，不改旧 venv 文件 |
| qualify_real_speech.py | 自选验证 WAV/静音 → 600 例数值统计、原模型预测、多套 RTL HEX | 核对实际划分、上游处理图、162 个权重；不是官方最终 600 例 |
| run_real_speech_rtl.py | 批量导出的 13 套 HEX → 现有 NICE/ICB TB 和汇总证据 | 只验证 v2；完整累加、写回、背压、复位、错误检查；不是 CPU SoC |
| summarize_real_speech.py | 数值/RTL 结果及 SHA 清单 → 中文报告与证据再核验 | 在两类测试全部完成后运行；不根据工具退出码猜测通过 |
| run_xsim.py | RTL/TB/HEX → Windows Vivado XSim build 日志 | 退出码及 ALL PASS 双重检查；默认 Vivado 2023.2 |
| run_linux.py | 相同材料 → VCS 或 Xcelium 日志 | --sim vcs/xrun；完整核功能，不是 CPU 或 STA |
| run_foundry_server.py / run_binding_server.py | 服务器真实宏/公共头 + 本方核 → 特定验证 | 有固定工作目录断言，属于早期专用入口；不用来自动改正式平台 |
| package_release.py | 源码和指定历史 build → dist ZIP | 历史打包器依赖旧 build，归档后需先恢复；当前正式包见 releases |

使用已有十六进制向量即可执行 RTL 仿真。重新导出语音矩阵需要 [TensorFlow 环境](../../03_过程与分析/05_工具/tf24_env/README.md)。Xcelium 基础测试见 [v2 功能记录](../../vm_eda/results/v2/functional/README.md)，XSim 的逐组核对见[语音日志](../validation_real_speech_20261102/logs/README.md)。
