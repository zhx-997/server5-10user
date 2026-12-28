# KWT-1 与蜂鸟 E203 · 版本与实验归档

2026 年全国大学生嵌入式芯片与系统设计竞赛 · 芯片设计赛道本科生组

分支 `archive/kwt-history` 保留各版源码、测试向量、原始报告和当时的目录结构。查阅旧版时，可按[版本对照](#版本对照)选择工程，再按[技术文档索引](docs/README.md)查找同一版本的设计说明、复现步骤和测量结果。现行 Stream72 工程在 `main`，可从 GitHub 文件列表上方的分支菜单切换。

[赛题与参赛材料](#赛题与参赛材料)　[Stream72 整机工程](#stream72-整机工程)　[版本对照](#版本对照)　[复现](#复现)　[数据与归档](#数据与归档)

本仓库从参赛团队的[早期协作仓库](VERIFICATION.md#版本与来源)派生。两个仓库的共同版本 `951ec030` 已包含 v1 至 v4.3 的独立计算核、测试向量和验证记录。早期文档中的 **Dense1** 与后续文档中的 **FC1** 都指 KWT-1 前馈网络的第一个线性层。

本仓库后续的工作集中在蜂鸟 E203 整机集成、数据装载与写回、门级验证和物理设计。归档中的 **Stream72** 沿用 v4.3 的点积与解码电路，通过寄存器启动分组 DMA，按行写回完整矩阵。[仓库来源与演进](docs/README.md#仓库来源与演进)列出各阶段的提交、源码和实验记录。

[同名技术文档与版本对应表](docs/README.md) · [E203 工程与源码依赖](soc/README.md) · [验证数据与计时范围](analysis/README.md)

| 版本 | 工艺与标准单元库 | 仿真、综合与物理设计 |
|:---|:---|:---|
| [参赛版 · GPIO 装载](CONTEST.md) | **SMIC 40 nm HVT** | **Synopsys VCS** 整机 RTL 仿真，**Design Compiler（DC）** 拓扑综合与时序分析 |
| [赛后重构 · Stream72](physical/stream72/README.md) | **Nangate45** | Verilator、Icarus Verilog 仿真，Yosys 综合，OpenROAD 布局布线，KLayout 检查版图 |

[参赛技术文档](docs/archive/KWT-FC1-submission.docx)表 18 列出了 SMIC 40 nm 标准单元库与 SRAM 模型。Stream72 保留了面向赛用库的 [DC 脚本](physical/stream72/contest_dc.tcl)，当前公布的 Stream72 版图、时序与功耗数据来自 Nangate45。

## 赛题与参赛材料

[docs/archive/](docs/archive/README.md) 集中保存参赛时的设计报告、技术文档和演示稿。赛时版本由处理器通过 GPIO 逐字搬运数据，后续 Stream72 由 DMA 接收和装载数据。

| 查阅内容 | 文档 | 资料范围 |
|:---|:---|:---|
| 赛题原文与评测条件 | [赛题指南](01_核心参考/赛题介绍.pdf) · [逐项对照](docs/requirements.md) | 本科组三项任务、总线与存储限制、精度判据、计时和评分方法 |
| 语音模型与硬件任务 | [项目导读](02_项目导读/README.md) · [模型论文](01_核心参考/模型论文.pdf) | 各层输入的来源、硬件承担的计算、输出矩阵的验证方法 |
| 赛时整机方案 | [竞赛版说明](CONTEST.md) · [提交版设计报告](docs/archive/KWT-FC1-report.pdf) | GPIO 装载与 E203 固件。报告图 2 为系统连接，表 16 为周期拆分，表 25 为面积分项 |
| 技术文档与答辩 | [提交版 Word](docs/archive/KWT-FC1-submission.docx) · [参赛演示](docs/archive/KWT-FC1-defense.pptx) | 提交时的电路、固件、仿真流程和演示讲稿 |
| 后续综合结果 | [综合更新版 Word](docs/archive/KWT-FC1-DC.docx) · [两次综合对照](docs/archive/README.md#两次综合的结果) | 更新版使用另一份网表，功耗按 12 项门级任务的开关活动估算 |

## Stream72 整机工程

Stream72 的技术文档随源码和实验记录分目录维护。以共享 SRAM 的写应答为例，硬件说明解释应答在什么条件下返回，验证记录给出每项任务节省的周期数，物理设计说明比较两种应答电路的功耗。

| 技术文档 | 所在目录 | 主要内容 |
|:---|:---|:---|
| [硬件设计与仿真](soc/stream72/README.md) | `soc/stream72/` | `firmware/` 存放驱动，`rtl/` 实现加速器，`platform/` 连接 E203，`tb/` 提供组件和整机测试 |
| [验证记录与复算](analysis/stream72/README.md) | `analysis/stream72/` | CSV 记录逐项周期与总线访问，JSON 汇总定点误差、门级测试和阵列对照结果 |
| [综合、时序与版图](physical/stream72/README.md) | `physical/stream72/` | 从综合入口和时钟约束到布局布线、寄生参数提取、逻辑等价性与功耗分析 |
| [开源工程复现](analysis/refs/README.md) | `analysis/refs/` | MGPR 的同输入误差与装载量对照，KWT-Stream-Engine 的总线测试和整机记录 |

[构建脚本](soc/stream72/build.py)列出整机实际使用的源文件。Stream72 复用 [v4.3 的点积单元](v4.3/rtl/kwt43_dot.sv)、[P8 的乘法器](soc/p8/rtl/kwt_mul16_pipe.sv)和 [P7 的子系统顶层](soc/p7/rtl/e203_subsys_top.v)。各目录中有同名模块时，编译范围以构建脚本为准。

[docs/stream72/](docs/stream72/) 保存四张 TikZ 示意图及源码，以及两张 KLayout 原色视图。

- **数据通路**　[整机连接](docs/stream72/system.svg) · [点积流水线](docs/stream72/dot.svg) · [装载与计算时序](docs/stream72/schedule.svg)
- **物理布局**　[宏单元布局](docs/stream72/floorplan.svg) · [整机布线](docs/stream72/routing.png) · [接口局部](docs/stream72/interconnect.png)

## 版本对照

### 独立计算核

自 v3 起，每版目录下的文档沿用同一套命名。以 v4.3 为例，[ARCHITECTURE.md](v4.3/ARCHITECTURE.md) 解释电路结构，[RESULTS.md](v4.3/RESULTS.md) 汇总各项实验，[SERVER_GUIDE.md](v4.3/SERVER_GUIDE.md) 给出运行步骤，[SERVER_RESULTS.md](v4.3/SERVER_RESULTS.md) 记录对应的服务器测试结果。

| 版本 | 主要变化 | 对照资料 |
|:---|:---|:---|
| [v1](v1/README.md) · [v2](v2/README.md) | 基线设计、乘法流水与相邻行计算重叠 | [RTL 与时序对比](v2/REPORT_V1_V2.md) · [fix1 验证报告](vm_eda/REPORT.md) |
| [v3](v3/README.md) · [v3.1](v3.1/README.md) | 八列并行、分段累加和权重预取 | [预取时序](v3.1/ARCHITECTURE.md) |
| [v4](v4/README.md) · [v4.1](v4.1/README.md) | 三行八列阵列、无损差分编码与 Block8 格式 | [描述符与数据格式](v4.1/integration/README.md) |
| [v4.2](v4.2/README.md) · [v4.3](v4.3/README.md) | 分层定点、残差编码、四路码流与 8 × 16 阵列 | [相同存储接口下的吞吐量](VERIFICATION.md#1-独立核吞吐) |

### E203 系统集成

[VERIFICATION.md](VERIFICATION.md) 分别统计 v4.3 独立核和 P7 整机的测试结果。两者均压缩写回，前者从接收 NICE 自定义指令开始计时，后者从装载开始计时。[HISTORY.md](HISTORY.md) 记录改用完整矩阵写回后，P8 系列和 GPIO72 在总线与装载方式上的变化。

| 工程 | 装载与写回方式 | 技术文档与结果 |
|:---|:---|:---|
| [P7](soc/p7/README.md) | E203 通过 NICE 启动，按列组通知装载进度，压缩写回 | [整机仿真](VERIFICATION.md#5-e203-固件驱动的系统仿真) · [逐层日志](analysis/p7_soc_excerpt.txt) |
| [P8 至 P8.3](soc/p8/) | 装载源位于系统译码器上游，按完整矩阵写回 | [P8.3 开发指南](docs/development.md) · [分模块综合与功耗](analysis/ppa/README.md) |
| [GPIO72](soc/gpio72/) | NICE 调度 DMA 从 GPIO 取数，经原系统总线写回完整矩阵 | [架构与接口](analysis/gpio72/ARCHITECTURE.md) · [装载协议对照](analysis/gpio72/README.md) |
| [Stream72](soc/stream72/) | E203 写控制寄存器启动，DMA 从 GPIO 分组装载，完整写回 | [单层时序](soc/stream72/README.md#41-单层时序对照) · [阵列比较](analysis/stream72/README.md#固定任务的阵列对照) |

## 复现

在仓库根目录使用 Python 3.11 或更新版本执行以下命令，可依次复核 Stream72 的 RTL 周期、定点误差和阵列比较结果。各命令的[输入文件与预期输出](analysis/stream72/README.md#复核已有记录)列在验证目录中。

```bash
python3 -B analysis/stream72/verify.py
python3 -B analysis/stream72/precision.py
python3 -B analysis/stream72/compare_arrays.py check
```

重新生成 Stream72 实验数据时，从 [RTL 构建与测试](soc/stream72/README.md#4-rtl-仿真与组件测试)和[语音样本准备](soc/stream72/README.md#5-语音样本与定点精度验证)开始。门级仿真和功耗分析还需[综合流程](physical/stream72/README.md#3-综合与物理实现流程)生成的网表与时序数据库。

早期工程分别使用 [P7 组件与矩阵测试](soc/p7/flow/run_local_units.py)、[P8 系列逐层对照](analysis/fc1/compare.py)和 [GPIO72 结果复核](analysis/gpio72/verify.py)。相关自动测试的触发条件和执行命令见 [.github/workflows/](.github/workflows/)。

## 数据与归档

- **模型与语音**　[01_核心参考/](01_核心参考/) 保存赛题、模型论文、上游代码和 [KWT-1 权重](01_核心参考/keyword-transformer-master/models_data_v2_12_labels/kwt1/)。[datasets/](datasets/README.md) 说明 Speech Commands V2 的获取方式和数据划分。
- **固定向量**　[v2/vec/](v2/vec/) 保存多版共用的原始输入和参数。[向量生成脚本](v4.3/py/scalar_vectors.py)据此重建 `v4.3/vec/streams/` 下的测试文件，Stream72 也使用这组向量。
- **设计过程**　[材料划分](材料划分.md)记录独立核与整机集成的交付分工。[03_过程与分析/](03_过程与分析/README.md) 保存各阶段的接口约定、设计取舍和调试资料。
- **早期工具**　[vm_eda/](vm_eda/README.md) 记录 v1、v2 的虚拟机验证流程。[shared/](shared/README.md) 说明共用库的存放范围。[tools/figures.py](tools/figures.py) 绘制 P8 系列的架构图和逐层周期图。
- **冻结包与历史记录**　[releases/](releases/README.md) 保存 v1、v2 及 fix1 的冻结包与校验值。[99_归档/](99_归档/README.md) 可按原路径查找历史中间文件。[同步记录](_同步记录/README.md) 保存首次导入清单。
