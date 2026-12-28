# v2 · GPDK045 快角点积时序

[v2 汇总](../README.md) · [慢角](../sta_eco_slow/README.md) · [同角门级测试](../gate_eco_fast/README.md)

1.1 V、0 °C 下，[建立余量](setup.rpt)为 +4.467 ns，[保持余量](hold.rpt)为 +0.007 ns。短路径另见 [near_hold.rpt](near_hold.rpt)。[约束](constraints.rpt)、[电气限制](drv.rpt)和[覆盖](coverage.rpt)按快角分别报告。

静态时序采用原始 Liberty。仿真使用的[兼容 SDF](sdf_compatibility_audit.json)将 2,042 个负检查限收紧为零，其他延迟保持原值。
