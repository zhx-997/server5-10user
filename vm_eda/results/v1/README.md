# v1 · 一级寄存乘法的虚拟机验证

[v1 设计](../../../v1/README.md) · [两版对照](../README.md) · [v2 同层记录](../v2/README.md) · [汇总数据](summary.json)

| 对象 | 原始文件 | 记录内容 |
|:---|:---|:---|
| 完整独立核 | [功能检查](functional/README.md) | 默认布局、半字交换与静音输入 |
| 点积单元结构 | [同相缓冲修复](eco_dot/README.md) | 原有 1,135 个单元，增加 396 个缓冲器 |
| slow 角 | [静态时序](sta_eco_slow/README.md) · [动态回标](gate_eco_slow/README.md) | 建立 +1.132 ns，保持 +0.213 ns |
| fast 角 | [静态时序](sta_eco_fast/README.md) · [动态回标](gate_eco_fast/README.md) | 建立 +4.483 ns，保持 +0.006 ns |

[timing_run.json](timing_run.json) 与 [eco_run.json](eco_run.json) 记录各阶段的执行情况。最终约束满足情况见汇总中的 `timing.reported_constraints_met`，两角功能检查见 `gate`。
