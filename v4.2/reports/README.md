# v4.2 · 分层定点实现的服务器日志

[流程脚本](../server_eda/README.md) · [映射摘要](../results/ppa.json) · [门级记录](../results/gate.json)

本版服务器日志对应四行八列核心。采用公共 SRAM 控制器复测 v4.2 的数据另存于 [v4.3 的对照文件](../../v4.3/results/paired_v42.json)。

map.log、regress.log 和 gate.log 分别记录综合/STA、RTL 回归和双角门级任务。make clean 先将已有 manual 文本证据归入带时间戳的子目录。公开可复核数字见 [服务器报告](../SERVER_RESULTS.md)。
