# Stream72 · 从一条写指令到关键词识别

[仓库首页](../../../README.md) · [识别短片](studio/README.md) · [硬件设计](../../../soc/stream72/README.md) · [同一样本的对照实验](#同一样本的对照实验) · [三维版图](#三维版图) · [重新生成动画](#重新生成动画)

蜂鸟 E203 执行 `sw a0, 0(s2)`，把 `0x052322C2` 写到 `0xA0080000`。这次寄存器写入启动 KWT-1 编码器第 2 层的第一线性层（FC1）。输入来自验证集编号 2 的语音 `yes`，层号和样本编号均从 0 开始。主机先计算声学特征和前序网络，把该层的输入矩阵、权重和偏置交给整机。测试台在固件通知完成后读出结果，主机再接续计算，得到关键词。

[![同一条语音的硬件执行时序与后续推理，末段从结果矩阵追踪到分类头](media/overview.gif)](media/execution.mp4?raw=true)

总图前 22 秒对应第 1 至 9 节。发送端给出任务信息时记为第 1 个周期，`T` 表示周期序号。下方四条时间带共用横轴，可据此判断装载、取数、计算和写回在哪些区间重叠。总图后 8 秒对应第 10 至 12 节，以矩阵元素和分类分数为观察对象。下表列出各章在“指令与推理”中的起始时间。

| 发令与装载 | 存储与调度 | 计算与返回 | 读回与推理 |
|:---|:---|:---|:---|
| 00:30 [① 处理器发令](#1-处理器发令) | 00:56 [④ 存储应答](#4-共享存储器应答) | 01:24 [⑦ 并行点积](#7-并行点积) | 01:52 [⑩ 读回与激活](#10-读回与激活) |
| 00:38 [② 总线切换](#2-总线切换) | 01:04 [⑤ 四路解码](#5-四路解码) | 01:34 [⑧ 成对写回](#8-成对写回) | 02:00 [⑪ 投影与残差](#11-投影与残差) |
| 00:46 [③ 分包装载](#3-分包装载) | 01:14 [⑥ 双页缓冲](#6-双页缓冲) | 01:44 [⑨ 完成确认](#9-完成确认) | 02:10 [⑫ 关键词输出](#12-关键词输出) |

[识别短片 · 74 秒](media/keyword.mp4?raw=true) · [分章影片 · 14 部共 3 分 28 秒](studio/README.md#分章影片) · [版图细节 · 26 秒](media/chip.mp4?raw=true) · [指令与推理 · 2 分 20 秒](media/execution.mp4?raw=true)

**本地播放**　将 [player.html](player.html) 与 [media/](media/) 保存在同一目录，用浏览器打开前者。“分章影片”从语音输入准备开始，逐节对照三维画面和技术图，最后比较三种推理结果。“指令与推理”按上表播放系统总图和 12 个环节，点击总图中的编号可直接跳转。空格暂停或播放，左右方向键逐帧查看。“单段循环”只重放所选章节。识别短片和分章影片每秒 24 帧，版图细节与技术合辑每秒 30 帧。硬件周期以画面中的 `T` 为准。

## 1. 处理器发令

[固件](../../../soc/stream72/firmware/stream.S)执行到地址 `0x800000EC`。这里的指令编码是 `0x00A92023`，对应一次 32 位存储操作。写入控制寄存器的数值来自 `a0`，目标地址来自 `s2`。

![第 53 周期，处理器把启动字写入控制寄存器，图中依次展开各位段](media/command.gif)

启动字的高 8 位指定包内传输间隔为 5 个周期。位 23 至 12 为 `0x232`，从低到高依次给出输入、权重和输出的移位参数。位 11 至 8 指定层号 2。位 7、6 均为 1，启用分组取数和定速传输。最低两位为二进制 `10`，表示开始计算。执行前，固件已发出独立的清零请求并确认清零完成。

## 2. 总线切换

[控制桥](../../../soc/stream72/rtl/fc1_bridge.sv)在第 53 个周期接收整字写入。下一周期，`active` 置位，[传输控制器](../../../soc/stream72/rtl/fc1_engine.sv)接管外设和系统存储请求。控制寄存器留在桥内，E203 可以继续轮询。

![控制桥切换两组选择器，处理器仍可读取本地控制寄存器](media/bridge.gif)

## 3. 分包装载

[装载器](../../../soc/stream72/rtl/fc1_loader.sv)先接收含 2,043 个有效字的输入包。随后 16 个参数包各携带一组权重和 16 个偏置，合计 4,889 个有效字。包尾的 17 个校验字只参与校验。GPIOB 的 33 次应答分别来自 17 个包的首字和 16 次包间切换。

![包内每 5 个周期接收一个有效字，包尾核对校验字并等待未完成写操作](media/loader.gif)

第一个参数包在第 11,880 个周期通过校验，此时仍有一笔写操作等待应答。到第 11,882 个周期，装载器才增加就绪组数。这个间隔决定了下一组权重何时可以读取。

## 4. 共享存储器应答

输入包在第 10,280 个周期通过放行条件。[共享 SRAM](../../../soc/stream72/platform/kwt_shared_sram.sv)在第 10,286 个周期接收第一笔读请求，下一周期返回输入码流长度 505。第 10,293 个周期，装载器向 `0xA0005000` 写入第一个权重长度字，存储器在同一周期应答。

![共享 SRAM 上的读请求、写请求、存储器应答及控制桥返回信号](media/sram.gif)

图中 `SRAM response` 取自存储器接口，`ICB return` 取自控制桥。应答从存储器经系统译码器返回，两个观察点相差一个周期。

## 5. 四路解码

[读端](../../../soc/stream72/rtl/fc1_reader.sv)将返回字交给四个[解码器](../../../soc/stream72/rtl/kwt43_unpack.sv)。图中从左向右按低位优先排列。每路有独立的位游标，遇到转义码直接取有符号原值，普通码则把残差加到同一路的前值上。

![四路变长码还原第 0 列，四个有符号数同时写入输入存储器](media/decode.gif)

第 10,477 个周期，四路同时写入第 0 列的前四行。恢复移位后的整数依次为 −5,652、−2,796、−3,288 和 −3,080。第 25 批只剩第 96 至 98 行，最后一路补零，并由[输入存储器](../../../soc/stream72/rtl/fc1_banks.sv)屏蔽写入。右侧灰度图用完整矩阵作位置参照。

## 6. 双页缓冲

[计算控制器](../../../soc/stream72/rtl/fc1_data.sv)对权重和结果各分配两页存储器。图中按偶数组使用 A 页、奇数组使用 B 页标注。第 17,948 个周期，阵列开始计算第 1 组。DMA 先写回第 0 组结果，随后在第 18,941 个周期启动第 2 组预取。

![权重页和结果页交替使用，计算与写回、预取的重叠区间按实际周期绘制](media/pages.gif)

第 1 组最后一行在第 19,559 个周期写入局部结果页。下一组预取到第 19,797 个周期才结束，因此阵列需等待数据就绪。第 19,799 个周期开始计算第 2 组。

## 7. 并行点积

[乘加阵列](../../../soc/stream72/rtl/fc1_array.sv)每次取 4 个输入和 16 个权重，形成 64 个乘积。图中取第 0 个列组的前 4 行。左侧显示当前项的操作数，右侧按乘积抵达[累加器](../../../soc/stream72/rtl/kwt43_dot.sv)的顺序重算第一个输出的部分和。

![四行十六列并行点积及第一个输出的 64 项部分和曲线](media/array.gif)

例如，第一项为 (−5,652) × (−248) = 1,401,696。加入偏置 −3,102,018 后得到 −1,700,322。64 项累加完毕，40 位结果为 2,637,310。按 F11 格式舍入后，第一个输出整数为 40。

## 8. 成对写回

[写回器](../../../soc/stream72/rtl/fc1_writer.sv)将第 0 行的前两个结果 40 和 9 分别放在低、高半字，组成 `0x00090028`。总线桥在第 17,953 个周期送出这个字，共享 SRAM 在第 17,954 个周期写入 `0xA0018000`。

![前两个有符号结果合并为一个字，左图按实际写地址逐步展开完整输出矩阵](media/writer.gif)

每组每行写入 8 个字，相邻两行首地址相差 512 字节。完成 99 行后，写回器回到第 0 行的下一列组。左图灰度取输出绝对值的平方根，右侧保留带符号的真实整数和总线字。最后一个字为 `0xFFBC0A78`，地址为 `0xA00245FC`。

## 9. 完成确认

第 44,971 个周期，共享 SRAM 接收末笔结果写入并应答。按 150 MHz 换算，计时窗口为 **299.81 µs**。这一项任务的 6,932 笔装载写、6,932 笔取数读和 12,672 笔结果写，合计 26,536 笔共享存储器访问。

![先收到末笔写应答，随后排空应答队列、撤销忙状态，处理器再次轮询后向 GPIOB 发出完成通知](media/status.gif)

应答在第 44,972 个周期返回写回器。第 44,974 个周期控制器报告完成，但该周期的处理器轮询仍采到忙状态。第 44,981 个周期，E203 收到空闲且无错误的状态字，随后在第 44,991 个周期写 GPIOB 通知发送端。最后两项发生在性能计时窗口之外。

## 10. 读回与激活

[读回模块](readback.sv)在测试台观测到 GPIOB 完成通知后，按地址顺序取出 `0xA0018000` 至 `0xA00245FC` 的 12,672 个字。每个字先取低半字，再取高半字，均按 16 位有符号整数解释。这样可以还原第 8 节分组写入的 99 × 256 个结果。

![从首个写回字拆出两个半字，按 F11 比例换算，逐点计算 GELU](media/activation.gif)

例如，`0x00090028` 中的 40 和 9 分别对应第 0 行的第 0、1 列。第一项为 $40/2^{11}=0.01953125$。主机对矩阵逐项计算 $\mathrm{GELU}(z)=z\Phi(z)$，其中 $\Phi$ 为标准正态分布的累积分布函数。第一项变为 0.00991780，矩阵形状保持不变。

## 11. 投影与残差

第二线性层（FC2）将每行的 256 个激活值投影到 64 维。图中曲线按列展开第一个输出的 256 项累加过程。该输出取决于整行激活值。

![第二线性层的部分和、残差相加和逐行归一化，显示第一个输出及其所在行](media/projection.gif)

第 0 行第 0 列的 FC2 输出约为 0.01381734，加上同一位置的残差输入 −2.7600074，得到 −2.7461901。层归一化使用这一行 64 个分量的均值和方差，再按模型参数缩放、平移。第一项变为 −2.6035979。所得 99 × 64 矩阵进入第 3 层。

## 12. 关键词输出

第 3 至 11 层依次处理这 99 行数据。第 0 行对应分类标记（CLS），其余 98 行对应语音帧。最后一层将第 0 行的 64 个分量送入分类头，得到 12 个原始分数（logits）。

![逐层更新 64 维分类向量，比较 12 类分数，最终选出 yes](media/recognition.gif)

这条语音的最高分为 `yes`，原始分数为 4.44846。图中对 12 个分数统一计算 Softmax，`yes` 占 90.7948%。这一数值描述单条语音的分类结果。600 条语音的逐层定点误差见[精度验证](../../../soc/stream72/README.md#5-语音样本与定点精度验证)。

## 同一样本的对照实验

三次实验都使用同一条语音和同一份 KWT-1 权重。动画采用中间一行的结果，以便将第 2 层的每一笔写入与[原始时序](trace.npz)对应起来。

| [记录](recognition.json) | FC1 计算方式 | 预测类别 | 该类的 Softmax 分数 |
|:---|:---|:---|---:|
| `float` | 12 层均使用浮点模型 | `yes` | 90.795290% |
| `one` | 第 2 层使用整机仿真读回值，其余层使用浮点模型 | `yes` | 90.794772% |
| `all` | 12 层依次调用整机仿真，每层都读回结果 | `yes` | 90.794879% |

在 `all` 实验中，主机每完成一层的后续运算，才为下一层生成输入。前两层的定点误差会改变第 2 层的输入，因此两次实验在这一层得到的结果也有差异。12 次独立 FC1 任务共写入 152,064 个结果字，计时窗口相加为 535,254 个周期。这个数只包含各次 FC1 任务，主机上的特征提取、注意力、激活、FC2、归一化及分类另行执行。

[中间矩阵](recognition.npz)保留了第 2 层的输入、激活、投影、残差和归一化结果，以及各层的分类向量。可用 [verify_recognition.py](verify_recognition.py) 从实际写地址重排数据，复算第 2 层的后续运算和最终分类头。逐层重新执行模型的步骤见[从语音重做对照实验](#从语音重做对照实验)。

## 三维版图

[![整片及局部版图，金色标记表示当前关注的模块或局部互连](media/chip.webp)](media/chip.mp4)

整片宽高为 3.48 mm，加速器宽高为 1.48 mm。整片和局部视图使用 KLayout 导出的布线图及 OpenDB 宏位置。两处引脚特写按 GDS 多边形构造三维实体，金属层高、厚度取自 Nangate45 工艺 LEF。几何模型保留视窗内相邻金属之间经由过孔相连的部分，窗口之外的连通关系需查阅完整设计。

| 视频位置 | 画面 | 实际依据 |
|:---|:---|:---|
| 00:00 | 整片与指令存储器 | [顶层宏位置](geometry/kwt_e203_soc_top.tsv)，含 256 块平台存储器和 1 个加速器硬宏 |
| 00:04 | 第 53 个周期的 `c_data[1]` | [控制桥西侧窗口](geometry/command.npz)，可见 M5 至 M3 的两处换层 |
| 00:08 | 加速器局部存储 | [加速器宏位置](geometry/fc1_bridge.tsv)，8 块输入、32 块权重和 32 块结果存储器 |
| 00:13 | 第 0 个乘加列 | [单列布线](geometry/column.png)，单列宽高均为 197.78 µm |
| 00:17 | 第 17,953 个周期的 `m_data[3]` | [控制桥北侧窗口](geometry/write.npz)，可见 M5、via5、M6 |
| 00:21 | 结果写入共享 SRAM | 起始位置为第 24 块，最后一个字落在第 36 块 |

公开工艺库给出的 SRAM 是抽象宏，画面保留实际边界。衬底、光照和金色高亮用于空间定位，亮度不表示功耗、温度或电流。原始 KLayout 配色与平面图见[原色视图](../README.md#klayout-原色视图)。这套版图对应赛后 Nangate45 工程，参赛版的 SMIC 40 nm HVT 综合见[参赛记录](../../../CONTEST.md)。

## 重新生成动画

仓库已保存[整机事件](trace.npz)、[中间矩阵](recognition.npz)、[分类记录](recognition.json)和[几何输入](geometry/)。[识别短片](studio/README.md#重新渲染)采用 Blender Cycles。以下命令从仓库根目录执行，用于生成技术动画和版图细节视频。`FONTS` 指向包含 `NotoSerifSC-VF.ttf`、Times New Roman 和 Consolas 常规及粗体、Times New Roman 斜体的字体目录。渲染程序使用的文件名见 [plate.py](plate.py)。版图细节视频需要 OpenGL 3.3 及支持离屏渲染的驱动。

```bash
set -euo pipefail
film=docs/stream72/animation
python3 -m pip install -r "$film/requirements.txt"
python3 -B "$film/verify_recognition.py"
python3 -B "$film/render.py" "$FONTS" build/film --format gif
python3 -B "$film/render.py" "$FONTS" build/film --format mp4
python3 -B "$film/render.py" "$FONTS" build/film --format mp4 --scene 0
python3 -B "$film/render.py" "$FONTS" build/film --format svg --scene 7 --time 5.6
python3 -B "$film/flight.py" "$film/geometry" "$FONTS" build/film/chip.mp4
python3 -B "$film/flight.py" "$film/geometry" "$FONTS" build/film/chip.webp --width 768
```

[story.py](story.py) 规定每段的观察点及周期映射。`--scene 0` 对应总图，1 至 12 对应分段编号。`--time` 的单位是该段内的秒。技术视频以 30 帧/秒输出，黑白循环图为 12.5 帧/秒，版图预览为 10 帧/秒。

### 重新采集 RTL 事件

按[硬件说明第 4、5 节](../../../soc/stream72/README.md#4-rtl-仿真与组件测试)准备 E203、交叉编译器、Verilator 和 `build/validation600/tasks`。用 Python 3.11 或更新版本执行。观察器通过 SystemVerilog `bind` 接入原测试台，只读取信号。

```bash
film=docs/stream72/animation
python3 -B "$film/capture.py" build/hbird/rtl/e203 build/validation600/tasks build/film/trace
python3 -B "$film/extract.py" build/film/trace/events.csv build/validation600/tasks build/film/trace.npz
```

[采集脚本](capture.py)核对四份输入及参考文件的 SHA-256。[观察器](observe.sv)记录控制写入、GPIO 握手、共享 SRAM 命令和应答、解码结果、乘积及结果提交。[提取程序](extract.py)核对全部包校验字、读写顺序和两侧接口时间，再从解码矩阵独立执行整数矩阵乘法，逐项核对 25,344 个输出，并与 [gate.csv](../../../analysis/stream72/gate.csv) 中 `suite=audio, layer=2` 的统计比较。

### 从语音重做对照实验

先按[语音样本与定点精度验证](../../../soc/stream72/README.md#5-语音样本与定点精度验证)准备 `build/commands` 和 `build/validation600/tasks`。沿用上节的 E203 与 Verilator 环境，用 Python 3.11 或更新版本编译带读回模块的仿真程序。脚本将第 2 层的 SRAM 内容与已知输出逐字节比较。

```bash
film=docs/stream72/animation
python3 -B "$film/capture.py" build/hbird/rtl/e203 build/validation600/tasks build/film/sram --readback
```

切换到上述第 5 节的 Python 3.8.20 与 TensorFlow 2.4.0 环境。[推理程序](continue_kwt.py)先核对 162 个权重张量，以模型直接推理结果校验逐层浮点计算，随后执行 `one` 和 `all`。输出目录须为新目录。

```bash
python3 -B "$film/continue_kwt.py" build/commands build/film/sram build/film/linked --all-layers
```

切回 Python 3.11 或更新版本，核对 12 份原始输入、计时记录和 SRAM 读回文件。`build/film/linked/recognition.json` 和 `recognition.npz` 保存本次运行的数据。

```bash
python3 -B "$film/verify_recognition.py" --raw build/film/linked
```

### 重新提取物理几何

[geometry.py](geometry.py) 使用 KLayout 0.30.14。重新提取需要[整机物理设计流程](../../../physical/stream72/README.md#3-综合与物理实现流程)的最终 GDS、整机与加速器两份 ODB 以及 FreePDK45 图层配置。程序按 [chip.json](../../../analysis/stream72/chip.json) 中的最终 GDS 校验值限定版图版本。下例中 `SOC` 和 `BRIDGE` 分别指向两份最终结果目录。

```bash
film=docs/stream72/animation
export GEOMETRY="$PWD/build/film/geometry"
mkdir -p "$GEOMETRY"
for folder in "$SOC" "$BRIDGE"; do
  PLACED_ODB="$folder/6_final.odb" openroad -no_init -no_splash -exit "$film/placement.tcl"
done
python3 -B "$film/geometry.py" "$SOC/6_final.gds" "$PDK/FreePDK45.lyp" "$GEOMETRY"
```

[chip.py](chip.py) 对照两份宏位置表和 GDS，检查加速器及 16 个乘加列的边界。相机路径见 [flight.py](flight.py)，实体、材质和后处理分别见 [solid.vert](solid.vert)、[solid.frag](solid.frag) 和 [finish.frag](finish.frag)。
