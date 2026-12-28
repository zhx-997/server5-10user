# v1 与 v2 · GPDK045 点积时序与 RTL 功能记录

[流程与工具版本](../README.md) · [跨工具报告](../REPORT.md) · [早期原始产物](../../99_归档/20261101_整理/05_VM原始验证产物.zip)

两版目录具有相同的结构。`functional/` 记录完整独立核的行为 SRAM 测试，`eco_dot/`、`sta_eco_*/` 和 `gate_eco_*/` 对应点积单元的结构、静态时序和门级仿真。下表余量取自各版 `summary.json` 中的 `timing.corners`，单位为 ns。

| 版本与修复记录 | slow 建立 | slow 保持 | fast 建立 | fast 保持 | 两角门级验证 |
|:---|---:|---:|---:|---:|:---|
| [v1](v1/README.md) · [396 个缓冲器](v1/eco_dot/README.md) | +1.132 | +0.213 | +4.483 | +0.006 | [slow](v1/gate_eco_slow/README.md) · [fast](v1/gate_eco_fast/README.md) |
| [v2](v2/README.md) · [526 个缓冲器](v2/eco_dot/README.md) | +1.260 | +0.076 | +4.467 | +0.007 | [slow](v2/gate_eco_slow/README.md) · [fast](v2/gate_eco_fast/README.md) |

四次门级测试均核对 32 个向量。若需核查完整 NICE 核在赛用工艺下的时序，参阅 [SMIC40 记录](../smic40/README.md)。后续 Stream72 的整机布线与寄生参数检查见[物理设计说明](../../physical/stream72/README.md)。
