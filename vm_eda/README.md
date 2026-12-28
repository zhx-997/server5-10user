# v1 与 v2 · 虚拟机验证流程

[技术文档表](../docs/README.md) · [跨工具报告](REPORT.md) · [两版原始记录](results/README.md) · [fix1 交付包](../releases/20261101_fix1/README.md)

本目录保存 v1、v2 的 RHEL 7 验证脚本与结果摘要。两版的 RTL 功能仿真覆盖完整 NICE 加速器，使用行为 SRAM。虚拟机的物理测量对象是 64 项点积单元。服务器的完整核测量另列于 [SMIC40 修复说明](smic40/README.md)和[跨工具报告](REPORT.md)。

## 工程目录与压缩包

| 仓库路径 | fix1 包内对应位置 | 内容 |
|:---|:---|:---|
| [vm_eda/](./) | `flow/` | 构建入口、工具环境与检查脚本 |
| [v1/](../v1/README.md) 或 [v2/](../v2/README.md) | `work/v1/` 或 `work/v2/` | 对应交付阶段的源码与测试台 |
| [results/](results/README.md) | `results/v1/` 或 `results/v2/` | 功能、结构、静态时序和 SDF 报告 |

原虚拟机脚本检查 `KWT_VM_ROOT` 和工程布局。以下目标在原验证环境的包根目录下执行，`flow/` 指解压后的目录。仓库中的 [Makefile](Makefile) 与 [env.sh](env.sh) 直接放在本页所在目录。

## 运行目标与数据来源

| 目标或阶段 | 脚本 | 检查内容 |
|:---|:---|:---|
| `make -C flow functional-v1`、`functional-v2` | [run_regression.py](run_regression.py) | 默认配置、替代布局、静音激活三组测试 |
| 点积综合与静态时序 | [run_timing.py](run_timing.py) · [close_timing.py](close_timing.py) | Genus 映射、Tempus 双角检查与缓冲调整 |
| 修复前后连接 | [audit_eco.py](audit_eco.py) | 旁路新增同相缓冲，比较原单元类型和引脚连接 |
| 动态回标 | [audit_sdf.py](audit_sdf.py) · [run_gate.py](run_gate.py) | 对照原始和兼容 SDF，在两个角分别核对 32 个点积 |
| `make -C flow check` | [summarize.py](summarize.py) | 汇总两版已有结果，分别检查约束、注释与功能标记 |

完整流程使用 `make -C flow v1` 或 `make -C flow v2`。记录对应 Xcelium 20.03-s001、Genus 21.10-p002_1 和 Tempus 21.12-s107_1。GPDK045 的 slow 角为 0.9 V、125 °C，fast 角为 1.1 V、0 °C。静态时序使用原 Liberty，门级仿真使用经核对的兼容 SDF。
