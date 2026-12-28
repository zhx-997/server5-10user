# v4.2 · 分层定点核心的综合与等价性

[运行步骤](../SERVER_GUIDE.md) · [服务器实测](../SERVER_RESULTS.md) · [测量摘要](../results/README.md) · [后续同接口复测](../../v4.3/results/paired_v42.json)

本版的 RTL 检查覆盖四种格式。分层定点路径的门级测试使用 v4.2 网表。v4.3 的公共 SRAM 对照另由下一版的 [paired43.py](../../v4.3/server_eda/paired43.py) 组织。

`daily.py` 提供手工编译、RTL 功能、吞吐、波形和常用时序目标。`qualify.py` 对完整 `kwt_nice_core` 映射；`manual_sta.tcl` 对同一网表分别做 SS/FF STA，保存建立/保持、全违例、时序覆盖和 SRAM 宏计数。`prune.py` 对 PT 报出的零负载 min-cap 点进行电气扇出检查；DC 只删除无使用者的单元，Formality 证明清理前后完整网表等价。`snapshot.py` 将通过的实现、证明与脚本哈希关联起来。`gate_sample.py` 在 150 MHz 以两份 SDF 各跑一次完整新格式矩阵。`evidence.py` 从当前日志、网表和输入哈希复核公开结果。

从 v4.2 目录执行 `make -C server_eda` 和本版根目录的 `make` 使用相同目标。工具启动配置沿用 v2，映射、日志和波形均由 v4.2 工程生成。
