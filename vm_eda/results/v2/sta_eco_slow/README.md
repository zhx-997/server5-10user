# v2 · GPDK045 慢角点积时序

[v2 汇总](../README.md) · [快角](../sta_eco_fast/README.md) · [同角门级测试](../gate_eco_slow/README.md)

0.9 V、125 °C 下，[建立余量](setup.rpt)为 +1.260 ns，[保持余量](hold.rpt)为 +0.076 ns。约束、电气限制和覆盖情况分别见 [constraints.rpt](constraints.rpt)、[drv.rpt](drv.rpt) 与 [coverage.rpt](coverage.rpt)。

静态时序采用原始 Liberty。仿真使用的[兼容 SDF](sdf_compatibility_audit.json)将 2,026 个负检查限收紧为零，其他延迟保持原值。
