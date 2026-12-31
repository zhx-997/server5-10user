# KWT-1 前馈线性层加速器与蜂鸟 E203

2026 年全国大学生嵌入式芯片与系统设计竞赛 · 芯片设计赛道本科生组

[工程目录](#工程目录)　[系统总图](#一条指令的执行过程)　[分章动画](#stage-0)　[逐层对照](#stage-13)　[参赛材料](#参赛材料)　[复现与验证](#复现与验证)　[历史版本](#历史版本)

`main` 保存赛后整机工程 **Stream72** 和[参赛时提交的技术资料](docs/archive/README.md)。两者都计算 KWT-1 前馈网络的第一个线性层（FC1）。赛时由蜂鸟 E203 逐字搬运输入，Stream72 改用 DMA 分组装载，处理器通过寄存器启动任务。

本仓库从参赛团队的早期协作仓库派生，沿用的计算核和整机版本见[仓库来源与演进](docs/README.md#仓库来源与演进)。历次开发版本保存在 **`archive/kwt-history`** 分支。

## Stream24 版 FC1 加速器

本分支保留 Stream72，新增 [Stream24 的电路和固件](soc/stream24/README.md)。80 个乘法器分成 5 行、16 列。每个权重连续使用两个周期，16 块单端口 SRAM 即可同时容纳两页权重。结果寄存器按批写回，局部 SRAM 总数从 72 块降至 24 块。

| 150 MHz，同一组 12 项语音任务 | Stream72 | Stream24 固定尺度 | Stream24 逐列尺度 |
|---|---:|---:|---:|
| 从开始装载到最后写应答的总周期 | 532,492 | 376,195 | 372,196 |
| FC1 吞吐量（项/秒） | 3,380.33 | 4,784.75 | 4,836.16 |
| 每项写回的 32 位字数 | 12,672 | 11,088 | 11,088 |
| 新增综合面积（Nangate45，mm²） | 0.650608 | 0.419674 | 0.419674 |
| 整机门级活动估算功耗（mW） | 501.83 | 277.58 | 277.74 |
| 每项能耗估算（µJ） | 148.46 | 58.01 | 57.43 |
| 600 条验证输入的最大逐层 NRMSE | 0.111691% | 0.318995% | 0.310335% |

两个 Stream24 配置使用同一份整机网表与固件。固定尺度直接按 F10 解码，全部输出合并的误差更低。[逐列尺度](analysis/stream24/columns.md)由主机保留 3 KiB 的尺度表，侧重吞吐量、每项能耗和最差层误差。功耗采用 Nangate45 典型角和门级仿真活动估算。

在 600 条验证输入的全部 7,200 项整机仿真中，固定尺度和逐列尺度分别为 4,774.97 和 4,826.08 项/秒。计入相邻任务之间的清零和握手，按 7,150 个有效启动间隔统计为 3,023.44 和 3,053.30 项/秒。运行 `python3 -B analysis/stream24/audit.py` 可从归档数据复算。

[同条件实验](analysis/stream24/README.md) · [复算程序](analysis/stream24/audit.py) · [物理实现](physical/stream24/README.md) · [与 hhaxi Q128 的同输入对照](analysis/refs/q128/README.md) · [30248 的配对乘法与总线](analysis/refs/finals30248/README.md)

下方影片、引脚观察、版图和逐周期实例均取自原 4×16 的 Stream72。

<a href="docs/stream72/animation/media/keyword.mp4?raw=true">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/media/keyword.jpg" />
    <img src="docs/stream72/animation/media/keyword.webp" width="100%" alt="从一秒语音输入进入封装和裸片，观察启动信号、乘加阵列、写回过孔，再回到仪器屏幕查看关键词 yes">
  </picture>
</a>

**一秒语音如何得到关键词 `yes`**　短片选取 KWT-1 第 2 层的 FC1 计算。镜头从测试台进入封装，依次观察启动引脚、乘加阵列和写回过孔。仿真测试台读出 12,672 个结果字后，主机继续执行网络的其余部分，输出 12 个类别的分数。

[识别短片 · 74 秒](docs/stream72/animation/media/keyword.mp4?raw=true) · [分章影片 · 14 部](docs/stream72/animation/studio/README.md#分章影片) · [版图细节 · 26 秒](docs/stream72/animation/media/chip.mp4?raw=true) · [指令与推理 · 2 分 20 秒](docs/stream72/animation/media/execution.mp4?raw=true)

测试台和封装采用三维示意模型。裸片的布局、金属与过孔取自 Stream72 的 [Nangate45 布线结果](docs/stream72/animation/studio/README.md#镜头与数据来源)。下载仓库后，在浏览器中打开 [player.html](docs/stream72/animation/player.html)，选择“分章影片”可连续观看 14 章。在“指令与推理”的总图中点击编号可进入对应环节。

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

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/overview.svg" />
  <img src="docs/stream72/animation/media/overview.gif" width="100%" alt="整机执行时序和后续推理。下方时间带显示数据装载、读取、阵列计算与结果写回的重叠区间，读回矩阵后继续到关键词输出。">
</picture>

第 10,286 个周期，读端已经开始取数。直到第 34,990 个周期，装载器才写入最后一个有效字。图中四条时间带显示各阶段重叠的区间。第 44,971 个周期，末笔写应答结束 FC1 计时。第 44,991 个周期，E203 通过 GPIOB 发出完成通知。

[总图视频 · 30 秒](docs/stream72/animation/media/overview.mp4?raw=true) · [静态时序图](docs/stream72/animation/plates/overview.svg) · [仿真记录与图中数值](docs/stream72/animation/README.md)

| 阶段 | 本页动画 | 本阶段的输出 |
|:---|:---|:---|
| 准备输入 | [语音分帧与定点编码](#stage-0) | 第 2 层 FC1 的输入矩阵，99 × 64 |
| 处理器与装载 | [① 发令](#stage-1) · [② 总线切换](#stage-2) · [③ 分包装载](#stage-3) | 1 个输入包和 16 个参数包 |
| 存储与调度 | [④ 存储应答](#stage-4) · [⑤ 四路解码](#stage-5) · [⑥ 双页缓冲](#stage-6) | 恢复移位的输入和按组就绪的权重 |
| 计算与返回 | [⑦ 并行点积](#stage-7) · [⑧ 成对写回](#stage-8) · [⑨ 完成确认](#stage-9) | 99 × 256 个定点数和 GPIOB 完成通知 |
| 主机推理 | [⑩ 读回与激活](#stage-10) · [⑪ 投影与残差](#stage-11) · [⑫ 关键词输出](#stage-12) | 12 类分数，最高的一项为 `yes` |
| 逐层对照 | [同一条语音的 12 次 FC1 计算](#stage-13) | 全浮点、单层仿真与逐层仿真的分类结果 |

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

若已安装 NumPy，执行 `python3 -B docs/stream72/animation/verify_recognition.py` 可从写地址和总线数据复原矩阵，复算 GELU、第二线性层、残差、归一化和分类头。重新执行 12 层需要语音数据、模型环境和 Verilator，见[对照实验步骤](docs/stream72/animation/README.md#从语音重做对照实验)。

## 历史版本

在 GitHub 文件列表上方打开分支菜单，选择 **`archive/kwt-history`**。该分支保留 v1 至 v4.3 的独立计算核、P7、P8 系列、GPIO72、各版报告和测试文件。原有路径以该分支的根目录为起点，例如 `v2/README.md`。

查找同名的设计说明、服务器测试报告或早期答辩稿，可按[版本与文档索引](docs/README.md#历史版本)定位。复现 Stream72 只需 `main` 中的项目文件及各节列明的外部依赖。

<a name="stage-0"></a>

## 输入准备　从一秒语音到第 2 层输入

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/input.svg" />
  <img src="docs/stream72/animation/media/input.gif" width="100%" alt="30 毫秒的窗口每次前移 10 毫秒，生成 98 帧声学特征。第 2 层输入的第 1 行首项解码后为 −2796。">
</picture>

语音取自 Speech Commands V2 验证集。主机每隔 10 ms 取一个 30 ms 的窗口，共得到 98 帧，每帧计算 40 个梅尔频率倒谱系数（MFCC）。模型把每帧投影到 64 维，再在首行加入分类标记。经过前两层及第 2 层的注意力计算和归一化，FC1 收到一张 99 × 64 的矩阵。

[本章影片 · 18 秒](docs/stream72/animation/media/stages/00-input.mp4?raw=true) · [静态图](docs/stream72/animation/plates/input.svg) · [样本与矩阵](reference/README.md#两组输入)

<details>
<summary>从浮点输入到⑤的解码结果，中间经过了哪些舍入？</summary>

行列从 0 开始计数。第 1 行首项约为 −1.3656107，乘以 2,048 后舍入为 −2,797。本层输入移位参数为 2，[编码程序](reference/py/rice.py)把它量化为 −699。解码器恢复移位后得到 −2,796。第 0 行的首项则从 −5,652 变为 −1,413，恢复移位后仍为 −5,652，⑦用它计算第一个点积。

</details>

<a name="stage-1"></a>

## ① 处理器发令

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/command.svg" />
  <img src="docs/stream72/animation/media/command.gif" width="100%" alt="程序计数器到达 0x800000EC，E203 把 a0 中的 32 位启动字写入 s2 指向的控制寄存器。">
</picture>

[固件](soc/stream72/firmware/stream.S)先清零并等待确认。执行到 `0x800000EC` 时，`s2` 保存控制寄存器地址，`a0` 保存启动字。第 53 个周期，控制桥接收这次写入。影片中从封装进入裸片后，金色导线标出启动字的第 1 位 `c_data[1]`。

[本章影片 · 18 秒](docs/stream72/animation/media/stages/01-command.mp4?raw=true) · [静态图](docs/stream72/animation/plates/command.svg) · [指令与位段](docs/stream72/animation/README.md#1-处理器发令)

<details>
<summary>一条存储指令如何指定层号和传输节拍？</summary>

指令编码 `0x00A92023` 指定源寄存器、地址和写入宽度。计算参数保存在待写入的数据 `0x052322C2` 中。高 8 位给出 5 个周期的传输间隔，第 11 至 8 位选中第 2 层，第 7、6 位启用分组读取和定速传输。最低两位为二进制 `10`，发起计算。

</details>

<a name="stage-2"></a>

## ② 总线切换

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/bridge.svg" />
  <img src="docs/stream72/animation/media/bridge.gif" width="100%" alt="控制桥在接收启动字后切换存储和外设请求源，CPU 仍可读取控制桥本地状态。">
</picture>

影片从[控制桥](soc/stream72/rtl/fc1_bridge.sv)的 `c_ready` 引脚进入。第 54 个周期，`active` 置位，外设请求与存储请求转由 DMA 发起。E203 仍可轮询任务状态，因为控制桥在本地识别并应答 `0xA0080000` 的访问。

[本章影片 · 12 秒](docs/stream72/animation/media/stages/02-bridge.mp4?raw=true) · [静态图](docs/stream72/animation/plates/bridge.svg) · [请求源与应答路径](docs/stream72/animation/README.md#2-总线切换)

<details>
<summary>怎样避免把处理器尚未收到的应答交给 DMA？</summary>

控制桥用 `cpu_mem` 和 `cpu_ppi` 分别记录处理器在存储、外设通路上尚未完成的访问。启动写入要等这两条通路空闲，还要避开新的处理器外设请求，随后才能交出总线。

</details>

<a name="stage-3"></a>

## ③ 分包装载

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/loader.svg" />
  <img src="docs/stream72/animation/media/loader.gif" width="100%" alt="一个输入包和十六个参数包按次序进入装载器。校验通过并收到最后一笔写应答后，参数组才就绪。">
</picture>

`p_valid` 标明外设请求有效。[装载器](soc/stream72/rtl/fc1_loader.sv)经 GPIO 先接收 2,043 个输入字，再接收 16 个参数包中的 4,889 个有效字。每个参数包提供一组权重和 16 个偏置。包尾校验字只用于检查传输。

[本章影片 · 13 秒](docs/stream72/animation/media/stages/03-loader.mp4?raw=true) · [静态图](docs/stream72/animation/plates/loader.svg) · [分组与放行条件](docs/stream72/animation/README.md#3-分包装载)

<details>
<summary>第一个参数包通过校验后，为什么还要等两个周期？</summary>

第 11,880 个周期，装载器已收到校验字，仍有一笔写请求等待应答。第 11,882 个周期，这笔写入得到确认，就绪组数才增加。读端据此判断何时可以读取该组。

</details>

<a name="stage-4"></a>

## ④ 共享存储器应答

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/sram.svg" />
  <img src="docs/stream72/animation/media/sram.gif" width="100%" alt="共享 SRAM 在第 10286 个周期接收首笔读请求，下一周期返回 505。写请求在接收当周期得到应答。">
</picture>

特写中的 `m_ready` 表示存储请求通路就绪。第 10,286 个周期，[共享 SRAM](soc/stream72/platform/kwt_shared_sram.sv)接收首笔读请求，下一周期返回 505，即第一路输入码流的长度。第 10,293 个周期，第一个权重长度字写入 `0xA0005000`，存储器在同一周期给出写应答。

[本章影片 · 12 秒](docs/stream72/animation/media/stages/04-sram.mp4?raw=true) · [静态图](docs/stream72/animation/plates/sram.svg) · [两个观察点的时序](docs/stream72/animation/README.md#4-共享存储器应答)

<details>
<summary>为什么图中的 SRAM 应答和总线返回相差一个周期？</summary>

前者取自存储器接口，后者取自控制桥。应答经过系统译码器再返回控制桥。⑨中末笔写入的两个时间点也相差一个周期。

</details>

<a name="stage-5"></a>

## ⑤ 四路解码

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/decode.svg" />
  <img src="docs/stream72/animation/media/decode.gif" width="100%" alt="四路位游标独立前进，恢复输入矩阵第 0 列。最后一批只有三行有效，第四路写入被屏蔽。">
</picture>

第 10,477 个周期，四个[解码器](soc/stream72/rtl/kwt43_unpack.sv)同时交出第 0 列的前四项，依次为 −5,652、−2,796、−3,288、−3,080。影片中的金色轮廓标出这些数写入的存储块。第 25 批只剩第 96 至 98 行，[输入存储器](soc/stream72/rtl/fc1_banks.sv)屏蔽第四路写入。

[本章影片 · 14 秒](docs/stream72/animation/media/stages/05-decode.mp4?raw=true) · [静态图](docs/stream72/animation/plates/decode.svg) · [码流与数值还原](docs/stream72/animation/README.md#5-四路解码)

<details>
<summary>为什么同时写入四个数，四路位游标却在不同位置？</summary>

四路分别读取各自的变长码流。普通码记录与同一路前值之差，转义码直接给出有符号原值。不同码字消耗的位数不同，因此每路分别维护游标。解码完成后，四个数才一起提交。

</details>

<a name="stage-6"></a>

## ⑥ 双页缓冲

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/pages.svg" />
  <img src="docs/stream72/animation/media/pages.gif" width="100%" alt="第 1 组使用 B 页计算期间，DMA 先写回第 0 组，再把第 2 组权重预取到 A 页。">
</picture>

[计算控制器](soc/stream72/rtl/fc1_data.sv)为权重和结果各分配两页。第 17,948 个周期，阵列开始用 B 页计算第 1 组。与此同时，DMA 从结果 A 页写回第 0 组，随后在第 18,941 个周期开始向权重 A 页预取第 2 组。

[本章影片 · 14 秒](docs/stream72/animation/media/stages/06-pages.mp4?raw=true) · [静态图](docs/stream72/animation/plates/pages.svg) · [计算与传输的重叠区间](docs/stream72/animation/README.md#6-双页缓冲)

<details>
<summary>两页缓冲能否覆盖这一组的全部传输时间？</summary>

第 19,559 个周期，第 1 组最后一行进入局部结果页。第 2 组的预取到第 19,797 个周期才结束。两次事件相隔 238 个周期，阵列在第 19,799 个周期开始计算第 2 组。

</details>

<a name="stage-7"></a>

## ⑦ 并行点积

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/array.svg" />
  <img src="docs/stream72/animation/media/array.gif" width="100%" alt="4 个输入与 16 个权重形成 64 个乘积，图中曲线逐项累加第一个点积，最后得到 2637310。">
</picture>

[乘加阵列](soc/stream72/rtl/fc1_array.sv)每次广播 4 个输入和 16 个权重，同时形成 64 个乘积。沿着第 0 列的第一个乘加单元看，首项为 (−5,652) × (−248) = 1,401,696。加上偏置 −3,102,018，再累加其余 63 项，得到 2,637,310。

[本章影片 · 14 秒](docs/stream72/animation/media/stages/07-array.mp4?raw=true) · [静态图](docs/stream72/animation/plates/array.svg) · [操作数与部分和](docs/stream72/animation/README.md#7-并行点积)

<details>
<summary>累加器中的 2,637,310 如何变成 40？</summary>

输入和权重分别有 11 位和 16 位小数，乘积与偏置均按 27 位小数累加。输出保留 11 位小数，[量化模块](soc/stream72/rtl/kwt_quantize.sv)将累加结果除以 65,536，再舍入至整数，得到 40。

</details>

<a name="stage-8"></a>

## ⑧ 成对写回

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/writer.svg" />
  <img src="docs/stream72/animation/media/writer.gif" width="100%" alt="第一个结果字组合低半字 40 与高半字 9，按列组逐行写入共享 SRAM。">
</picture>

[写回器](soc/stream72/rtl/fc1_writer.sv)把 40 放在低半字、9 放在高半字，合成 `0x00090028`。影片标出的 `m_data[3]` 在这个字中取值为 1。第 17,953 个周期，控制桥送出该字。下一周期，SRAM 将它写入 `0xA0018000`。

[本章影片 · 16 秒](docs/stream72/animation/media/stages/08-writer.mp4?raw=true) · [静态图](docs/stream72/animation/plates/writer.svg) · [写地址与矩阵位置](docs/stream72/animation/README.md#8-成对写回)

<details>
<summary>为什么第 9 个字的地址从第 0 行跳到了第 1 行？</summary>

每组只覆盖 16 列，每行有 8 个字属于这一组。第 9 笔写入第 1 行首址 `0xA0018200`，与第 0 行首址相差 512 字节。写完 99 行后，下一组从第 0 行的 `0xA0018020` 开始。16 组覆盖 12,672 个字。

</details>

<a name="stage-9"></a>

## ⑨ 完成确认

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/status.svg" />
  <img src="docs/stream72/animation/media/status.gif" width="100%" alt="第 44971 个周期收到末笔 SRAM 写应答，第 44981 个周期 E203 读到空闲，第 44991 个周期发出 GPIOB 通知。">
</picture>

**第 44,971 个周期结束 FC1 计时。** 按 150 MHz 折算，这次任务用时 299.81 µs。影片中的 `c_rsp` 是控制桥返回处理器的应答信号。E203 在第 44,981 个周期读到空闲且无错误的状态字，随后在第 44,991 个周期通过 GPIOB 发出完成通知。

[本章影片 · 11 秒](docs/stream72/animation/media/stages/09-status.mp4?raw=true) · [静态图](docs/stream72/animation/plates/status.svg) · [末笔应答与轮询](docs/stream72/animation/README.md#9-完成确认)

<details>
<summary>从最后一次写入到处理器通知，20 个周期内发生了什么？</summary>

第 44,972 个周期，写回器收到末笔应答。第 44,974 个周期控制器报告完成，但当次轮询采到的忙标志仍为 1。下一次轮询确认空闲后，固件执行状态检查，再写 GPIOB。此时仿真测试台可以读取完整矩阵。

</details>

<a name="stage-10"></a>

## ⑩ 读回与激活

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/activation.svg" />
  <img src="docs/stream72/animation/media/activation.gif" width="100%" alt="测试台按地址读回结果。首字低半字 40 除以 2048 为 0.01953125，逐项计算 GELU。">
</picture>

[仿真测试台](docs/stream72/animation/readback.sv)从 `0xA0018000` 读到 `0xA00245FC`，每个字先取低半字，再取高半字。主机把 25,344 个有符号整数分别除以 2,048，恢复为 99 × 256 的实数矩阵。⑧中的 40 对应 0.01953125，经过 GELU 激活后约为 0.00991780。

[本章影片 · 12 秒](docs/stream72/animation/media/stages/10-activation.mp4?raw=true) · [静态图](docs/stream72/animation/plates/activation.svg) · [读回顺序与激活函数](docs/stream72/animation/README.md#10-读回与激活)

<details>
<summary>怎样确定输入后续网络的是 SRAM 中实际写入的数值？</summary>

读回模块在 GPIOB 通知后直接读取仿真存储数组。[复核程序](docs/stream72/animation/verify_recognition.py)另取总线记录，按地址排序，核对 12,672 个地址连续且无重复，再把每个字拆成两个半字。两条路径恢复的矩阵逐项一致。

</details>

<a name="stage-11"></a>

## ⑪ 投影与残差

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/projection.svg" />
  <img src="docs/stream72/animation/media/projection.gif" width="100%" alt="曲线展示第二线性层第一个输出的 256 项乘积累加过程。加上残差后，沿每行 64 个分量做层归一化。">
</picture>

第二线性层（FC2）把一行的 256 个激活值投影回 64 维。图中的曲线从偏置起算，依次加入 256 项乘积。第 0 行第 0 列得到约 0.01381734，加上原输入 −2.7600074 后为 −2.7461901。按行归一化并应用模型的缩放和平移参数后，该项为 −2.6035979。

[本章影片 · 14 秒](docs/stream72/animation/media/stages/11-projection.mp4?raw=true) · [静态图](docs/stream72/animation/plates/projection.svg) · [投影与归一化](docs/stream72/animation/README.md#11-投影与残差)

<details>
<summary>为什么残差相加要放在第二线性层之后？</summary>

这条残差支路保留的是 FC1 之前的 99 × 64 输入。经过 FC1 和 GELU，主支路有 256 列。FC2 将它恢复到 64 列，两条支路此时可以逐元素相加。第 3 层接收归一化后的全部 99 行。

</details>

<a name="stage-12"></a>

## ⑫ 关键词输出

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/recognition.svg" />
  <img src="docs/stream72/animation/media/recognition.gif" width="100%" alt="第 2 至 11 层的第 0 行组成分类向量序列，最终的 12 类分数中 yes 排名第一。">
</picture>

第 3 至 11 层继续更新 99 行数据。最后一层的第 0 行保留了分类标记的 64 个分量。分类头将它们映射成 12 个原始分数，其中 **`yes` 最高，约为 4.44846**。画面对 12 个分数统一计算 Softmax，`yes` 在这条样本上的得分为 90.7948%。

[本章影片 · 19 秒](docs/stream72/animation/media/stages/12-recognition.mp4?raw=true) · [静态图](docs/stream72/animation/plates/recognition.svg) · [各层的分类向量](docs/stream72/animation/README.md#12-关键词输出)

<details>
<summary>分类头只取第 0 行，其余 98 帧怎样影响结果？</summary>

各层自注意力计算使用完整序列。分类标记在这个过程中与语音帧交换信息。最后一层输出后，分类头只需读取更新后的第 0 行。左图每行是同一个分类标记经过一层计算后的 64 个分量。

</details>

<a name="stage-13"></a>

## 逐层对照　同一条语音的 12 次 FC1 计算

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/stream72/animation/plates/series.svg" />
  <img src="docs/stream72/animation/media/series.gif" width="100%" alt="按层号统计 12 次独立 FC1 仿真，共 535254 个周期，写入 152064 个结果字。三种方式的最高分均对应 yes。">
</picture>

① 至 ⑫ 只将第 2 层 FC1 交给整机仿真，便于跟踪同一次寄存器写入。这里改为从第 0 层开始，主机逐层提交 FC1 任务，每次都取回结果，再计算下一层的输入。12 次任务共写入 152,064 个结果字，**FC1 计时窗口合计 535,254 个周期**。主机上的特征提取、注意力和后续计算在这些窗口之外执行。

| 同一份权重、同一条语音 | 预测类别 | 该类的 Softmax 分数 |
|:---|:---|---:|
| 全浮点模型 | `yes` | 90.795290% |
| 第 2 层 FC1 采用整机读回值 | `yes` | 90.794772% |
| 12 层 FC1 逐层采用整机读回值 | `yes` | 90.794879% |

[本章影片 · 21 秒](docs/stream72/animation/media/stages/13-series.mp4?raw=true) · [静态图](docs/stream72/animation/plates/series.svg) · [实验记录](docs/stream72/animation/recognition.json) · [复现步骤](docs/stream72/animation/README.md#从语音重做对照实验)

<details>
<summary>为什么两次仿真中第 2 层的周期数相同，输出矩阵却有差异？</summary>

两次任务的装载字数和计时窗口相同。逐层实验中，第 0、1 层的定点误差已经传到第 2 层，输入矩阵随之变化。两份 SRAM 记录的校验值可在 `runs.one.tasks[0]` 和 `runs.all.tasks[2]` 中对照。600 条语音的逐层矩阵误差另见[精度验证](soc/stream72/README.md#5-语音样本与定点精度验证)。

</details>

[返回系统总图](#一条指令的执行过程) · [工程目录](#工程目录) · [实验与数据文件](docs/stream72/animation/README.md#同一样本的对照实验)
