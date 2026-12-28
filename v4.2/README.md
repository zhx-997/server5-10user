# v4.2 · 四行八列 Dense1 与分层定点

[上一版 v4.1](../v4.1/README.md) · [下一版 v4.3](../v4.3/README.md) · [技术文档表](../docs/README.md)

本版采用逐层移位参数和可逆残差编码。v4.3 沿用这组定点参数，改用四路码流与 8 × 16 阵列。比较两版吞吐量时，需匹配共享存储器接口。

| 使用场景 | 12 项任务的 v4.2 周期数 | 对应记录 |
|:---|---:|:---|
| 评估分层定点相对 v4.1 的变化 | 887,349 | [v4.2 固定组及总线条件](RESULTS.md) |
| 比较 v4.2 与 v4.3 的阵列及码流组织 | 712,077 | [公共 SRAM 控制器复测](../v4.3/results/paired_v42.json) · [两版对照](../v4.3/RESULTS.md) |

同一组 600 个验证输入，最大逐层 NRMSE 从 v4.1 的 **1.32842%** 降到 **0.14181%**，最差单样本单层为 **0.19385%**。150 MHz、固定 12 个冷任务实测 **2,028.51 tasks/s**；12 类语音代表输入合计 144 个任务为 **1,916.67 tasks/s**。合成压力组为 **1,276.68 tasks/s**。[结果、慢层及边界](RESULTS.md)

四行八列阵列、精度优先的分层定点和可逆残差编码共用同一份 RTL 与网表。SMIC40 布局前 150 MHz 慢角建立余量 **+0.947604 ns**，保持 **+0.153858 ns**，整核面积 **0.397244 mm²**，较 v4.1 **+16.59%**。[模块关系](ARCHITECTURE.md) · [服务器实测](SERVER_RESULTS.md)

## 设计与验证资料

| 查阅内容 | 文档与文件 |
|---|---|
| 复现实验 | [操作指南](SERVER_GUIDE.md) · [流程脚本](server_eda/README.md) · [运行报告](reports/README.md) |
| 计算与接口 | [RTL 模块](rtl/README.md) · [C 接口和内存布局](integration/README.md) |
| 功能与逐层周期 | [测试台](tb/README.md) · [模型](py/README.md) · [向量](vec/README.md) · [原始结果](results/README.md) |
| 工艺实现 | [构建目录](build/README.md) · [映射网表](implementation/README.md) |
| 交付与变更 | [分类包](packages/README.md) · [发布清单](releases/README.md) · [阶段归档](history/README.md) · [设计沿革](HISTORY.md) |
