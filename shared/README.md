# 共用工艺库与各版本的综合配置

服务器的共享目录保存库选择记录 `library_selection.json` 和获授权的工艺文件。各版的时钟约束、综合及静态时序脚本随对应工程维护。公开仓库保留脚本和测量摘要，受许可约束的库文件留在原环境。

| 工程 | 配置与结果 |
|:---|:---|
| v1、v2 的 SMIC40 实现修复 | [fix1 工艺说明](../vm_eda/smic40/README.md) · [虚拟机验证范围](../vm_eda/REPORT.md) |
| v3 至 v4.3 的独立核 | 各版的 `server_eda/` 和 `SERVER_RESULTS.md`，例如 [v4.3 流程](../v4.3/server_eda/README.md) |
| P8.2、P8.3 的公开库实验 | [Nangate45 分模块测量](../analysis/ppa/README.md) |
| Stream72 | [公开工艺整机实现与赛用接口](../physical/stream72/README.md) |
