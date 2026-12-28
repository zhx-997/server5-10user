# Stream72 设计图与版图

[技术文档目录](../README.md) · [硬件设计与仿真](../../soc/stream72/README.md) · [综合与版图](../../physical/stream72/README.md)

本目录对应寄存器启动的 Stream72。上一级的 [architecture.svg](../architecture.svg) 与 [performance.svg](../performance.svg) 对应 P8 系列，两版的装载与启动方式不同。

| 图件 | 可编辑源文件 | 图中数据或电路来源 |
|:---|:---|:---|
| [整机数据通路](system.svg) | [system.tex](system.tex) | [接口选择](../../soc/stream72/rtl/fc1_bridge.sv)与[数据控制](../../soc/stream72/rtl/fc1_data.sv) |
| [64 项点积](dot.svg) | [dot.tex](dot.tex) | [乘法器](../../soc/p8/rtl/kwt_mul16_pipe.sv)与[分段累加](../../v4.3/rtl/kwt43_dot.sv) |
| [装载与计算重叠](schedule.svg) | [schedule.tex](schedule.tex) | [commit.csv](../../analysis/stream72/commit.csv) 中 `worst` 第 0 层、4 行阵列、模式 2 和 3 |
| [宏单元布局](floorplan.svg) | [floorplan.tex](floorplan.tex) | [整机坐标](../../physical/stream72/chip_place.tcl)与[加速器坐标](../../physical/stream72/place.tcl) |

[figure.tex](figure.tex) 统一设置字体、箭头和线宽。四图的 LaTeX 与 dvisvgm 命令见[硬件说明末尾](../../soc/stream72/README.md#51-两种写应答方式的配对实验)。

## KLayout 原色视图

[导出脚本](../../physical/stream72/views.py)读取同一份整机 GDS 和 FreePDK45 图层配置。下图显示整机布线，右侧的 16 个乘加列可与上表的布局图逐一对照。

<p align="center"><a href="routing.png"><img src="routing.png" width="520" alt="Stream72 整机布线与右侧的十六个乘加列"></a></p>

[接口局部](interconnect.png)取自加速器西侧 `g_rdata[0]` 附近，视窗为 14 µm × 8 µm。图层与过孔说明见[宏单元边界检查](../../physical/stream72/README.md#38-宏单元边界与过孔间距)。
