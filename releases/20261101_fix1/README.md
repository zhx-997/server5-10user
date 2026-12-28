# 2026-11-01 · v1 与 v2 的 fix1 实现修复

[交付包总览](../README.md) · [初次冻结](../20261101_v2/README.md) · [修复报告](../../vm_eda/REPORT.md) · [虚拟机流程](../../vm_eda/README.md)

fix1 保留 v1 和 v2 各 10 个可综合 RTL 文件，调整映射实现和验证流程。v1 对应 [v1_reset](../../v1/REVISION_FIX1.md)，v2 对应 [v2_eco5](../../v2/REVISION_FIX1.md)。

| 本地压缩包 | 清单中的文件数 | 字节数 | SHA-256 |
|:---|---:|---:|:---|
| [v1_fix1.zip](v1_fix1.zip) | 321 | 10,537,802 | [校验文件](v1_fix1.zip.sha256) |
| [v2_fix1.zip](v2_fix1.zip) | 335 | 10,678,698 | [校验文件](v2_fix1.zip.sha256) |

## 包内目录与实验范围

`work/v1/` 或 `work/v2/` 保存工程副本，`flow/` 保存运行脚本，`results/` 保存结果。原验证环境下可用 `make -C flow check` 检查已有记录。日常阅读可直接查[各版结果索引](../../vm_eda/results/README.md)。

| 检查 | 范围 |
|:---|:---|
| 虚拟机功能仿真 | 完整 NICE 加速器 RTL、行为 SRAM、默认和替代配置、静音激活 |
| 虚拟机 STA 与 SDF | GPDK045 点积单元，v1 和 v2 各有慢角、快角两组 32 项动态测试 |
| 赛用服务器 | SMIC40 的完整核与点积时序，完整核第 0 层 SDF 另见[服务器修复说明](../../vm_eda/smic40/README.md) |

`sta_slow` 和 `sta_fast` 是修复前的记录。最终结果对应 `sta_eco_slow`、`sta_eco_fast`、`gate_eco_slow`、`gate_eco_fast` 及各版 `summary.json`。两套库的网表、SDF 和压缩包校验值分别归档。
