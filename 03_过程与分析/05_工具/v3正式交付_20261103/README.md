# 2026-11-03 · v3 正式交付工具

[过程工具索引](../README.md) · [v3 工程](../../../v3/README.md) · [交付与验收清单](../../../v3/releases/README.md)

这里保留 v3 从文件核对到正式目录验收的三个阶段。

| 脚本 | 作用 | 对应材料 |
|:---|:---|:---|
| [prepare_v3.py](prepare_v3.py) | 登记源文件、向量和五个分类包的校验值 | [原始源码清单](../../../v3/releases/source_manifest.json) |
| [install_v3.py](install_v3.py) | 校验待安装文件、复用已登记的 v2 输入、检查 v3 实现 | [分类包](../../../v3/packages/README.md) · [映射版本](../../../v3/implementation/README.md) |
| [accept_v3.py](accept_v3.py) | 核对基础功能、双角时序、波形及 SDF 短探针，记录源码清单的哈希 | [验收记录](../../../v3/releases/verification.json) |

v3.1 及以后版本采用各版的 `py/delivery.py`。两套流程的清单用途见 [v3.1 发布说明](../../../v3.1/releases/README.md)。
