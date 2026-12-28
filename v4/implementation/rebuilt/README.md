# v4 · rebuilt 最终映射与回标

[v4 实现目录](../README.md) · [静态时序](../../results/ppa.json) · [动态测试](../../results/gate.json)

第一轮候选的单元负载问题另见 [first_candidate.json](../../results/first_candidate.json)。本目录对应最终网表，引用门级结果时需与本版的时序文件配套。

服务器下级 synth_kwt_nice_core/ 含 mapped.v、mapped.ddc、area.rpt、qualification.json、resize_audit.json，manifest.json 锁定源与网表。修改 RTL/约束后须执行 make synth 重新鉴定，并以同一新配置运行 timing 和功能对照。
