# v4.1 · Block8 测试与双角运行日志

[流程脚本](../server_eda/README.md) · [功能与时序摘要](../results/README.md) · [发布校验](../releases/README.md)

服务器按运行阶段保存日志。完整帧握手次数见 [workloads.json](../results/workloads.json)，SDF 回标见 [gate.json](../results/gate.json)，两者使用的仿真模型不同。

mapping.log 对应完整原始映射。若进行了单元大小调整，修订资格另记 eco.log。regress.log 为 VCS 扩展回归，immediate.log 和 gate.log 为两类额外验证，release.log 为发布校验。可公开结果见 [服务器验收](../SERVER_RESULTS.md)。
