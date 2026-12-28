# 2026-11-01 · v1 与 v2 初次冻结

[交付包总览](../README.md) · [后续 fix1](../20261101_fix1/README.md) · [两版 RTL 与时序对照](../../v2/REPORT_V1_V2.md)

本目录同时保存 v1 基线和 v2 三级流水实现。目录名中的 `v2` 标明本轮交付时的版本。两包均包含各自的 `RELEASE_MANIFEST.json`，下表文件数不计清单本身。

| 压缩包 | 文件数 | 字节数 | 校验依据 |
|:---|---:|---:|:---|
| [v1.zip](v1.zip) | 488 | 11,278,469 | [v1_package.json](v1_package.json) |
| [v2.zip](v2.zip) | 279 | 9,687,599 | [v2_package.json](v2_package.json) |

## 原始记录与后续修复

原版中的 v2 还保留两处电容违例。复核修复后的实现时，查 [v2_eco5 的修订记录](../../v2/REVISION_FIX1.md)和 [fix1 对照](../../vm_eda/REPORT.md)。后续 [13 组语音矩阵](../../v2/validation_real_speech_20261102/README.md)属于 11 月 2 日的扩展测试。

同名服务器交付包还包含工艺映射与时序产物，因此与本地 ZIP 的大小和校验值不同。`server_packages_observed.json` 记录当时在服务器端观察到的结果。核对本目录下载文件时使用上表两份本地清单。
