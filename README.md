# KWT-1 前馈线性层加速器与蜂鸟 E203

2026 年全国大学生嵌入式芯片与系统设计竞赛 · 芯片设计赛道本科生组

[工程目录](#工程目录)　[一条指令的执行过程](#一条指令的执行过程)　[参赛材料](#参赛材料)　[复现与验证](#复现与验证)　[历史版本](#历史版本)

`main` 保存赛后整机工程 **Stream72** 和[参赛时提交的技术资料](docs/archive/README.md)。两者都计算 KWT-1 前馈网络的第一个线性层（FC1）。赛时由蜂鸟 E203 逐字搬运输入，Stream72 改用 DMA 分组装载，处理器通过寄存器启动任务。

本仓库从参赛团队的早期协作仓库派生。沿用的计算核、后续完成的整机设计及两项开源工程对照，分别列在[仓库来源与演进](docs/README.md#仓库来源与演进)中。历次开发版本集中保存在 **`archive/kwt-history`** 分支。

[![从 3.48 mm 见方的整机版图进入控制桥引脚、乘加阵列和写回过孔，再回到共享存储器](docs/stream72/animation/media/chip.webp)](docs/stream72/animation/media/chip.mp4)

**Stream72 布线后版图。** 右侧为 1.48 mm × 1.48 mm 的加速器。两处特写分别沿启动位 `c_data[1]` 和写回数据位 `m_data[3]` 展开金属与过孔。几何取自 Nangate45 布线结果，金色标注对应本次仿真涉及的模块及局部连线。

[三维版图视频 · 26 秒 · 1080p](docs/stream72/animation/media/chip.mp4) · [整机与九个环节 · 1 分 44 秒 · 1080p](docs/stream72/animation/media/execution.mp4) · [图层与数据来源](docs/stream72/animation/README.md#三维版图)

下载仓库后，用浏览器打开 [player.html](docs/stream72/animation/player.html)，可按章节切换两部视频。在“指令与模块”的系统总图上点击任意编号，即可查看该模块的工作过程。

## 工程目录

| 目录 | 主要内容 | 技术文档 |
|:---|:---|:---|
| [soc/](soc/README.md) | E203 启动固件、总线接口、加速器 RTL 和测试台 | [寄存器、数据通路与整机仿真](soc/stream72/README.md) |
| [reference/](reference/README.md) | KWT-1 模型与权重、原始矩阵、量化参数和向量生成程序 | [固定输入与语音样本的关系](reference/README.md#两组输入) |
| [analysis/](analysis/README.md) | 逐层周期、精度、门级活动、面积和能耗记录 | [Stream72 验证与复算](analysis/stream72/README.md) · [MGPR 和 KWT-Stream-Engine 对照](analysis/refs/README.md) |
| [physical/](physical/README.md) | 综合约束、布局布线、寄生参数提取、时序和等价性检查 | [从乘加列到整机版图](physical/stream72/README.md) |
| [docs/](docs/README.md) | 赛题原文、模型论文、参赛文件和设计图 | [赛题逐项对照](docs/requirements.md) · [图纸与源文件](docs/stream72/README.md) |

## 一条指令的执行过程

以验证集中的语音样本 `yes` 为例，观察编码器第 2 层的 FC1 计算。层号从 0 开始。[固件](soc/stream72/firmware/stream.S)执行 `sw a0, 0(s2)`，把启动字 `0x052322C2` 写入地址 `0xA0080000`。下图以测试台发出任务信息为第 1 个周期，右上角的 `T` 是整机周期数。

[![E203 发令后，GPIO 分组装载、四路解码、阵列计算与写回在同一周期轴上展开](docs/stream72/animation/media/overview.gif)](docs/stream72/animation/README.md)

第 10,286 个周期，读端已经开始取数。直到第 34,990 个周期，装载器才写入最后一个有效字。下方四条时间带显示各阶段重叠的区间，箭头表示数据与控制信号的方向。分段动画沿用总图中的编号。

| 处理器与装载 | 存储与调度 | 计算与返回 |
|:---|:---|:---|
| [① 处理器发令](docs/stream72/animation/README.md#1-处理器发令) | [④ 共享存储器应答](docs/stream72/animation/README.md#4-共享存储器应答) | [⑦ 并行点积](docs/stream72/animation/README.md#7-并行点积) |
| [② 总线切换](docs/stream72/animation/README.md#2-总线切换) | [⑤ 四路解码](docs/stream72/animation/README.md#5-四路解码) | [⑧ 成对写回](docs/stream72/animation/README.md#8-成对写回) |
| [③ 分包装载](docs/stream72/animation/README.md#3-分包装载) | [⑥ 双页缓冲](docs/stream72/animation/README.md#6-双页缓冲) | [⑨ 完成确认](docs/stream72/animation/README.md#9-完成确认) |

<details>
<summary>静态数据通路与 LaTeX 图纸</summary>

![Stream72 整机数据通路，GPIO 装载、读取与结果写回共用蜂鸟 E203 的系统总线](docs/stream72/system.svg)

**图 1　Stream72 数据通路。** [固件](soc/stream72/firmware/stream.S)给出层号及传输参数。[装载器](soc/stream72/rtl/fc1_loader.sv)确认一组数据写入共享 SRAM 后，[计算阵列](soc/stream72/rtl/fc1_array.sv)即可开始处理。每层的 99 × 256 个 INT16 结果由[写回器](soc/stream72/rtl/fc1_writer.sv)按行写成 12,672 个 32 位字。

[点积流水线](docs/stream72/dot.svg) · [装载与取数时序](docs/stream72/schedule.svg) · [宏单元布局](docs/stream72/floorplan.svg) · [整机布线原图](docs/stream72/routing.png)

</details>

## 参赛材料

| 设计与工艺 | 文档及适用范围 |
|:---|:---|
| [参赛版 · SMIC 40 nm HVT](CONTEST.md) | [提交版设计报告](docs/archive/KWT-FC1-report.pdf)与[技术文档](docs/archive/KWT-FC1-submission.docx)记录 VCS 整机仿真和 Design Compiler 拓扑综合。[答辩演示](docs/archive/KWT-FC1-defense.pptx)概括装载流程与测试结果。 |
| [参赛版 · 后续综合](docs/archive/README.md#两次综合的结果) | [综合更新版 Word](docs/archive/KWT-FC1-DC.docx)采用另一份综合网表，以 12 项门级任务的开关活动估算功耗。引用面积和时序时应采用同一份网表的数据。 |
| [赛后 Stream72 · Nangate45](physical/stream72/README.md) | 采用 Verilator、Icarus Verilog、Yosys、OpenROAD 和 KLayout 完成仿真、综合与版图检查。赛用库的 [DC 脚本](physical/stream72/contest_dc.tcl)及所需条件见[工艺接口](physical/stream72/README.md#5-赛用-smic40-工艺接口)。 |

[赛题指南](docs/赛题介绍.pdf)第 7、8 页列出本科组三项任务，第 10 至 13 页规定精度、计时与评分方法。[任务对照表](docs/requirements.md)将每项要求对应到实现模块和验证记录。

## 复现与验证

在仓库根目录使用 Python 3.11 或更新版本。以下命令只需标准库，依次复核逐层周期、定点误差和阵列对照结果。

```bash
python3 -B analysis/stream72/verify.py
python3 -B analysis/stream72/precision.py
python3 -B analysis/stream72/compare_arrays.py check
```

重新仿真从[准备 E203、生成向量与编译固件](soc/stream72/README.md#4-rtl-仿真与组件测试)开始。默认配置为 4 × 16 阵列、分组取数、共享 SRAM 同周期写应答。按 150 MHz 折算，24 项固定任务共 1,057,241 个周期，吞吐量为 3,405.09 项/秒。[验证目录](analysis/stream72/README.md#测试集与计时范围)另列 12 项语音任务和 600 条输入逐层测试的结果。

## 历史版本

在 GitHub 文件列表上方打开分支菜单，选择 **`archive/kwt-history`**。该分支保留 v1 至 v4.3 的独立计算核、P7、P8 系列、GPIO72、各版报告和测试文件。原有路径以该分支的根目录为起点，例如 `v2/README.md`。

查找同名的设计说明、服务器测试报告或早期答辩稿，可按[版本与文档索引](docs/README.md#历史版本)定位。复现 Stream72 只需 `main` 中的项目文件及各节列明的外部依赖。
