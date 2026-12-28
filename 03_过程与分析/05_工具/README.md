# 模型环境、实现核查与交付工具

[过程资料总览](../README.md) · [历史归档](../../99_归档/README.md) · [验证记录](../../analysis/README.md)

## 按实验阶段查找

| 日期与版本 | 资料 | 对应结果 |
|:---|:---|:---|
| 11 月 1 日，v1 | [模型核查](本轮查证_20261101/README.md) · [平台原件](服务器取证_20261101/README.md) · [RTL 接口](RTL实施取证_20261101/README.md) | [首次服务器检查](服务器验证_20261101/README.md) |
| 11 月 1 日，v2 与 fix1 | [流水优化](V2优化_20261101/README.md) · [虚拟机与服务器对照](VM验证_20261101/README.md) | [跨工具报告](../../vm_eda/REPORT.md) · [工作区整理](整理工作区_20261101/README.md) |
| 11 月 2 日，v1、v2 分版 | [服务器目录整理](服务器整理_20261102/README.md) | [分版说明存档](服务器整理_20261102/server_docs/README.md) |
| 11 月 3 日，v3 | [正式交付脚本](v3正式交付_20261103/README.md) | [v3 交付清单](../../v3/releases/README.md) |

## 按依赖关系查找

[tf24_env](tf24_env/README.md) 与 [python_runtimes](python_runtimes/README.md) 分别是模型运行环境和基础解释器。[checkpoint_deps](checkpoint_deps/README.md) 支持独立读取模型参数。[vnc_client_deps](vnc_client_deps/README.md) 属于历史平台操作工具。当前 Stream72 的构建与语音验证所需版本见[硬件说明](../../soc/stream72/README.md#5-语音样本与定点精度验证)。
