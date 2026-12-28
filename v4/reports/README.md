# v4 · 候选实现、最终映射与门级日志

[版本总览](../README.md) · [两阶段实验](../history/README.md) · [公开数据](../results/README.md)

按写回格式比较周期时使用 [functional.json](../results/functional.json)。查电容修复后的时序时使用 [ppa.json](../results/ppa.json)。下列日志名对应服务器实际运行目录。

服务器的 mapping.log 和 functional.log 属于首轮候选。final_function.log 对应修订后 35 套 VCS 回归，final_map.log 保留单处电容未修时的 DC/PT。final_eco.log 为冻结映射及四个频点，gate_final.log 对应两角完整矩阵的 SDF 仿真。fast_return.log 核对 ICB 同拍返回，check.log 包括基础功能、STA 与成对计时。公开证据见 [服务器验收](../SERVER_RESULTS.md)。
