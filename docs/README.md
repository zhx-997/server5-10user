# KWT-1 技术文档与版本对应表

[仓库首页](../README.md) · [项目导读](../02_项目导读/README.md) · [整机工程](../soc/README.md) · [验证数据](../analysis/README.md)

仓库中的 Dense1 和 FC1 都指 KWT-1 前馈网络的第一个线性层。同一层输入可以用于独立核、整机和赛时方案的测试。核对结果时应同时确定装载接口、计算阵列、写回格式和计时起点。

## 仓库来源与演进

GitHub 页面标出的上游是[团队早期协作仓库](../VERIFICATION.md#版本与来源)。两条开发线共同保留了截至 `951ec030` 的历史。下表按本仓库 `main` 的提交记录列出关键变化，提交号用于定位当时的文件版本。

| 阶段 | 提交 | 设计内容与核查入口 |
|:---|:---|:---|
| 共同版本 | `951ec030` | [v1](../v1/README.md) 至 [v4.3](../v4.3/README.md) 的独立核、[原始矩阵](../v2/vec/README.md)和各版数值模型。v4.3 使用四路码流与 8 × 16 阵列 |
| E203 集成 | `46017985`、`36309280`、`40c6d0db` | [P7](../soc/p7/README.md) 的固件与分组控制、[P8 系列](../soc/p8/README.md)的完整矩阵写回、总线请求交接和乘法器调整。各版周期见 [fc1/](../analysis/fc1/README.md) |
| Stream72 数据通路 | `c92397ba`、`ef9be452` | [驱动](../soc/stream72/firmware/stream.S)通过内存映射寄存器启动任务，[装载器](../soc/stream72/rtl/fc1_loader.sv)按包确认进度，[共享 SRAM 控制器](../soc/stream72/platform/kwt_shared_sram.sv)支持写入同周期应答 |
| 整机实现与对照 | `2d5c53fa`、`741e0143` | [布线后时序与等价性](../analysis/stream72/chip.json)、[三种阵列与两组对照](../analysis/stream72/README.md)、[同输入语音实验](../analysis/refs/README.md#33-相同浮点输入下的定点误差与装载量) |

共同版本之后，上游继续维护 `v4.4/`、`v4.5/` 和 `final/`。其中 `final/` 对应任务 1、2 的 v4.3-timing r8。本仓库按 P7、P8、GPIO72 和 Stream72 组织[整机代码](../soc/README.md)，[参赛材料](archive/README.md)按实际提交和综合阶段归档。

### 模块复用与外部参考

[Stream72 构建脚本](../soc/stream72/build.py)直接选用 v4.3 的点积、解码、量化和存储模块，另从 P7、P8 选取子系统顶层和乘法器。KWT-1 的[模型与预训练权重](../01_核心参考/keyword-transformer-master/)提供浮点参考，蜂鸟 E203 的源码版本见[整机构建步骤](../soc/stream72/README.md#4-rtl-仿真与组件测试)。

[MGPR 与 KWT-Stream-Engine](../analysis/refs/README.md) 是另行复现的开源设计。MGPR 的参数组织和写应答方式用于对照分组调度，KWT-Stream-Engine 的写应答计数用于核对装载进度。复现实验所用的第三方模块、版本和测试输入在各自的记录中列明。

<details>
<summary>用 Git 核对沿用的计算核与后续新增文件</summary>

在包含上述提交的仓库根目录执行。第一条比较共同版本和阵列实验发布时的 v4.3 RTL 与量化参数，两个版本的这些文件内容一致。第二条列出同一时段内 Stream72 的整机源码、实验记录和物理设计文件变化。

```bash
git diff --stat 951ec030 741e0143 -- v4.3/rtl v4.3/py/profile42.json
git diff --stat 951ec030 741e0143 -- soc/stream72 analysis/stream72 physical/stream72
```

例如，[点积单元](../v4.3/rtl/kwt43_dot.sv)可追溯至共同版本。沿着 [Stream72 阵列](../soc/stream72/rtl/fc1_array.sv)和[写回器](../soc/stream72/rtl/fc1_writer.sv)可查到后续如何调度该单元、组织 16 列结果并写回共享 SRAM。

</details>

## 赛时材料与开发文档

| 资料 | 对应版本及用途 | 配套记录 |
|:---|:---|:---|
| [赛题要求与计分](requirements.md) | 本科组的任务、计时和误差判据，附各版适用范围 | [赛题原文](../01_核心参考/赛题介绍.pdf) |
| [CONTEST.md](../CONTEST.md) | 赛时 GPIO 与 E203 固件逐字装载，NICE 启动，完整写回 | [提交版报告及演示](archive/README.md) |
| [VERIFICATION.md](../VERIFICATION.md) | v4.3 独立核与 P7 整机，均使用压缩输出，分别统计周期 | [v4.3 测量](../v4.3/results/README.md) · [P7 日志摘录](../analysis/p7_soc_excerpt.txt) |
| [HISTORY.md](../HISTORY.md) | P8 至 P8.3 的接口演进和 GPIO72 的装载实验 | [P8 周期](../analysis/fc1/README.md) · [GPIO72 记录](../analysis/gpio72/README.md) |
| [development.md](development.md) | P8.3 的构建、固件、分组控制与总线测试 | [P8.3 源码](../soc/p8/README.md) · [分模块综合](../analysis/ppa/README.md) |
| Stream72 系列文档 | 通过内存映射寄存器启动，DMA 分组装载，按行写回完整矩阵 | [硬件](../soc/stream72/README.md) · [验证](../analysis/stream72/README.md) · [物理设计](../physical/stream72/README.md) |

提交版 PDF 与提交版 Word 记录同一阶段。名称中带 DC 的 Word 使用后续综合网表和门级活动，引用面积、时序和功耗时应选用[同一列的测量结果](archive/README.md#两次综合的结果)。`KWT-r8.pptx` 介绍 v4.3 时期的早期架构。

## 独立核的同名文档

下表以 v4.3 为例。v3 至 v4.3 各目录内的同名文件分别针对本版电路。v1 和 v2 的早期说明见 [implementation_spec.md](../v1/implementation_spec.md) 和 [ARCHITECTURE_V2.md](../v2/ARCHITECTURE_V2.md)。

| 查阅目的 | 入口 | 与相邻文档的关系 |
|:---|:---|:---|
| 理解设计取舍 | [ARCHITECTURE.md](../v4.3/ARCHITECTURE.md) | 从数据通路进入 [RTL 模块表](../v4.3/rtl/README.md)，文件编译次序见 [rtl.f](../v4.3/rtl.f) |
| 编写驱动或生成输入 | [integration/](../v4.3/integration/README.md) | 描述符和接口对应 [Python 数值模型](../v4.3/py/README.md) 与 [向量布局](../v4.3/vec/README.md) |
| 确定测试覆盖范围 | [tb/](../v4.3/tb/README.md) | 说明各测试台的激励、输出检查及总线模型。运行命令见 [SERVER_GUIDE.md](../v4.3/SERVER_GUIDE.md) |
| 引用测量结果 | [RESULTS.md](../v4.3/RESULTS.md) | 按问题比较结果。[SERVER_RESULTS.md](../v4.3/SERVER_RESULTS.md) 记录服务器条件，[results/](../v4.3/results/README.md) 保存可复算字段 |
| 查原始实现和交付范围 | [server_eda/](../v4.3/server_eda/README.md) | 区分流程脚本、[运行报告](../v4.3/reports/README.md)、[分类压缩包](../v4.3/packages/README.md)与[文件校验清单](../v4.3/releases/README.md) |

## 三组容易混用的数据

- **v3.1 的两个周期数。** [v3.1 原报告](../v3.1/RESULTS.md)以 `core_cycles` 对照 v3，合计 3,454,643 个周期。[v4 的基线复测](../v4/RESULTS.md)从 NICE 指令握手计时，v3.1 合计 3,455,514 个周期。比较 v4 的输出编码时使用后者。
- **v4.2 的两套总线条件。** [v4.2 原报告](../v4.2/RESULTS.md)的固定组为 887,349 个周期。换用公共 E203 SRAM 控制器后，[同接口复测](../v4.3/results/paired_v42.json)为 712,077 个周期。后者与 v4.3 的 193,356 个周期使用相同存储接口。
- **Stream72 的两种面积。** 4 × 16 的加速器和共享存储控制器分别综合后合计 0.650088 mm²。按整机网表统计为 0.650608 mm²。[物理设计第 2 节](../physical/stream72/README.md#2-映射面积与统计范围)列出差额来源。阵列选型采用整机网表的结果。

## 图纸

[architecture.svg](architecture.svg) 与 [performance.svg](performance.svg) 对应 P8 系列，绘图入口为 [figures.py](../tools/figures.py)。[Stream72 图纸目录](stream72/README.md)单列 TikZ 示意图、KLayout 原色视图及其数据来源。
