# 项目导读

[仓库首页](../README.md) · [技术文档与版本](../docs/README.md) · [赛题要求](../docs/requirements.md) · [竞赛提交版](../CONTEST.md) · [Stream72 硬件设计](../soc/stream72/README.md)

本目录从一段语音的处理过程讲到 E203 如何启动矩阵运算。前馈网络的第一个线性层在早期代码中写作 Dense1，在整机文档中写作 FC1。四篇导读主要以 v1 和 v2 为例。表中最后一列给出同一问题在当前工程中的位置。

## 语音、计算与验证

| 导读 | 主要内容 | 当前工程的对应章节 |
|:---|:---|:---|
| [从语音到赛题](01_从语音到赛题.md) | 一段录音如何进入 KWT-1，各编码器层如何生成输入，三项本科任务如何划分 | [赛题与实现对照](../docs/requirements.md#1-stream72-的实现与赛题要求) |
| [模块与数据流](02_模块与数据流.md) | 以早期八路设计为例，说明控制器、乘加器、缓存和握手信号的关系 | [任务启动与装载](../soc/stream72/README.md#1-任务启动与数据装载) · [定点乘加与阵列](../soc/stream72/README.md#2-定点乘加与阵列组织) |
| [调试与 E203 接入](03_调试与E203接入.md) | 如何对照浮点模型、定点模型和 RTL，如何定位接口与存储器错误 | [总线与寄存器](../soc/stream72/README.md#3-共享存储器与总线接口) · [RTL 测试](../soc/stream72/README.md#4-rtl-仿真与组件测试) |
| [本科组语音验证](05_本科语音验证到底要做什么.md) | FC1 输出矩阵与最终语音分类结果的区别，样本选择与误差计算 | [语音实验](../soc/stream72/README.md#5-语音样本与定点精度验证) · [测试集与计时范围](../analysis/stream72/README.md#测试集与计时范围) |

以 [Stream72 的精度记录](../analysis/stream72/accuracy.json)为例，`layers` 中每一项汇总该层的 600 条输入，`validation_tasks` 中每一项对应一条输入和一层参数。核查最大逐层误差时取前者，核查 12 项性能测试的单项误差时取后者。早期 v2 导读使用的记录另列在下方。

## 导读所用的早期工程

v2 的[模块清单](../v2/rtl/README.md)与第二篇导读相对应。[语音验证报告](../v2/validation_real_speech_20261102/README.md)记录了 600 条输入的数值检查和 377 项 RTL 测试，最大逐层 NRMSE 为 0.03891237%。仿真与综合的命令见 [v2 服务器手册](../v2/SERVER_GUIDE.md)，对应结果见[服务器记录](../v2/SERVER_RESULTS.md)。

后续各版沿用了部分模块名，但对并行度、读写顺序和码流格式作了调整。下列文档可以和第二、三篇导读对照阅读。

| 主题 | 设计文档 | 实验与接口 |
|:---|:---|:---|
| 八列并行与权重预取 | [v3 模块](../v3/rtl/README.md) · [v3.1 预取时序](../v3.1/ARCHITECTURE.md) | [v3 构建](../v3/SERVER_GUIDE.md) · [v3.1 逐层对照](../v3.1/RESULTS.md) |
| 输出编码和描述符 | [v4 数据格式](../v4/integration/README.md) · [v4.1 软件接口](../v4.1/integration/README.md) | [v4 结果](../v4/RESULTS.md) · [v4.1 精度与吞吐量](../v4.1/RESULTS.md) |
| 分层定点与四路码流 | [v4.2 架构](../v4.2/ARCHITECTURE.md) · [v4.3 阵列](../v4.3/ARCHITECTURE.md) | [v4.3 接口](../v4.3/integration/README.md) · [独立核与 P7 整机验证](../VERIFICATION.md) |
