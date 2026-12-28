# v1 · 整数参考模型与仿真脚本

[v1 总览](../README.md) · [实现规格](../implementation_spec.md) · [输入矩阵](../vec/README.md) · [测试台](../tb/README.md)

本目录从模型权重和输入激活生成独立核的参考值。数值计算在 [numeric_model.py](numeric_model.py)，硬件测试由 [run_xsim.py](run_xsim.py) 或 [run_linux.py](run_linux.py) 调用。600 条语音的批量验证由 [v2 脚本](../../v2/py/README.md)完成。

| 文件 | 输入 → 输出 | 使用边界 |
|---|---|---|
| numeric_model.py | 编码 X/W/b → int64 软件累加、RNE、int16 Y、饱和计数 | 独立整数金模；RTL 必须逐位相同；不用 TensorFlow |
| export_weights.py | 指定 best_weights → 12 套 Dense1 W/b NPZ + format.json | 检查 checkpoint SHA 和 shape；不训练、不改原权重 |
| make_vectors.py | 现有参数 + 测试数据 → ../vec/*.hex | 会写固定向量目录；平时仿真不需要运行 |
| capture_activations.py | 原模型 + smoke/真实 WAV manifest → report.json、首样本 12 层 RTL HEX | 统计全部样本但只导出首样本；split 合法性需独立确认 |
| run_xsim.py | RTL/TB/HEX → Windows Vivado XSim build 日志 | 退出码及 ALL PASS 双重检查；默认 Vivado 2023.2 |
| run_linux.py | 相同材料 → VCS 或 Xcelium 日志 | --sim vcs/xrun；完整核功能，不是 CPU 或 STA |
| run_foundry_server.py / run_binding_server.py | 服务器真实宏/公共头 + 本方核 → 特定验证 | 有固定工作目录断言，属于早期专用入口；不用来自动改正式平台 |
| package_release.py | 源码和指定历史 build → dist ZIP | 历史打包器依赖旧 build，归档后需先恢复；当前正式包见 releases |

使用已有十六进制向量即可执行 RTL 仿真。重新提取模型激活需要 [TensorFlow 环境](../../03_过程与分析/05_工具/tf24_env/README.md)。Xcelium 的实测计数见 [v1 功能记录](../../vm_eda/results/v1/functional/README.md)，各条命令的输入格式见[调试导读](../../02_项目导读/03_调试与E203接入.md)。
