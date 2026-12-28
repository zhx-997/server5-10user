# v2 · 三级乘法与行重叠的虚拟机验证

[v2 设计](../../../v2/README.md) · [两版对照](../README.md) · [v1 同层记录](../v1/README.md) · [汇总数据](summary.json)

| 对象 | 原始文件 | 记录内容 |
|:---|:---|:---|
| 完整独立核 | [功能检查](functional/README.md) | 沿用 v1 的三组输入，默认配置另测三级乘法及行间重叠 |
| 点积单元结构 | [同相缓冲修复](eco_dot/README.md) | 原有 1,335 个单元，增加 526 个缓冲器 |
| slow 角 | [静态时序](sta_eco_slow/README.md) · [动态回标](gate_eco_slow/README.md) | 建立 +1.260 ns，保持 +0.076 ns |
| fast 角 | [静态时序](sta_eco_fast/README.md) · [动态回标](gate_eco_fast/README.md) | 建立 +4.467 ns，保持 +0.007 ns |

[timing_run.json](timing_run.json) 和 [eco_run.json](eco_run.json) 记录执行阶段，最终判据保存在各工艺角的报告中。另一次 [v2 语音验证](../../../v2/validation_real_speech_20261102/README.md)使用 13 组向量，统计范围与本目录的静音用例不同。
