# Stream72 设计图与版图

[技术文档目录](../README.md) · [硬件设计与仿真](../../soc/stream72/README.md) · [综合与版图](../../physical/stream72/README.md)

## 动画与对应的实验

| 内容 | 观察对象 | 依据 |
|:---|:---|:---|
| [整机总图](animation/media/overview.gif) · [九段分解动画](animation/README.md#1-处理器发令) | 编码器第 2 层的一次 FC1 任务，从处理器发令至完成确认 | [整机事件](animation/trace.npz)与[门级逐层记录](../../analysis/stream72/gate.csv)的 `audio` 第 2 层 |
| [彩色三维版图](animation/README.md#三维版图) | 整片、加速器、单个乘加列、启动与写回引脚 | [最终布线记录](../../analysis/stream72/chip.json)和[版图几何](animation/geometry/) |

## 静态图纸

四张设计图对应寄存器启动的 Stream72。系统图说明装载和写回经过的总线，点积图展开单个计算单元，时序图对照两种取数方式，布局图标出乘加列与存储器的位置。

| 图件 | 可编辑源文件 | 图中数据或电路来源 |
|:---|:---|:---|
| [整机数据通路](system.svg) | [system.tex](system.tex) | [接口选择](../../soc/stream72/rtl/fc1_bridge.sv)与[数据控制](../../soc/stream72/rtl/fc1_data.sv) |
| [64 项点积](dot.svg) | [dot.tex](dot.tex) | [乘法器](../../soc/stream72/rtl/kwt_mul16_pipe.sv)与[分段累加](../../soc/stream72/rtl/kwt43_dot.sv) |
| [装载与计算重叠](schedule.svg) | [schedule.tex](schedule.tex) | [commit.csv](../../analysis/stream72/commit.csv) 中 `worst` 第 0 层、4 行阵列、模式 2 和 3 |
| [宏单元布局](floorplan.svg) | [floorplan.tex](floorplan.tex) | [整机坐标](../../physical/stream72/chip_place.tcl)与[加速器坐标](../../physical/stream72/place.tcl) |

[figure.tex](figure.tex) 统一设置字体、箭头和线宽。四图的 LaTeX 与 dvisvgm 命令见[硬件说明末尾](../../soc/stream72/README.md#51-两种写应答方式的配对实验)。

## KLayout 原色视图

[导出脚本](../../physical/stream72/views.py)读取同一份整机 GDS 和 FreePDK45 图层配置。下图显示整机布线，右侧的 16 个乘加列可与上表的布局图逐一对照。

<p align="center"><a href="routing.png"><img src="routing.png" width="520" alt="Stream72 整机布线与右侧的十六个乘加列"></a></p>

[接口局部](interconnect.png)取自加速器西侧 `g_rdata[0]` 附近，视窗为 14 µm × 8 µm。图层与过孔说明见[宏单元边界检查](../../physical/stream72/README.md#38-宏单元边界与过孔间距)。
