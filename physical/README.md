# FC1 物理设计文件索引

[Stream24 的门级仿真、面积和时序分析](stream24/README.md)采用 5×16 阵列。以下三级设计流程对应 Stream72。

[仓库首页](../README.md) · [综合与物理实现步骤](stream72/README.md#3-综合与物理实现流程) · [整机电路](../soc/README.md) · [版图与图纸](../docs/stream72/README.md)

物理实现按乘加列、加速器、E203 整机三个层次展开。默认阵列有 16 列，每列 4 个乘加单元。下一级版图使用上一级导出的宏单元外形、引脚位置和接口时序。

| 设计层次 | 输入与约束 | 结果及用途 |
|:---|:---|:---|
| 乘加列 `fc1_column` | [列综合配置](stream72/column.mk) · [时钟约束](stream72/stream.sdc) | 生成单列宏，供加速器重复放置 |
| 加速器 `fc1_bridge` | [加速器配置](stream72/bridge.mk) · [宏单元放置](stream72/place.tcl) | 连接 16 个乘加列与 72 块内部 SRAM，[独立综合与版图记录](../analysis/stream72/implementation.json)用于核对这一层 |
| 整机 `kwt_e203_soc_top` | [整机配置](stream72/chip.mk) · [顶层约束](stream72/soc.sdc) · [整机布局](stream72/chip_place.tcl) | 集成 E203、外设、加速器与平台存储器。[整机记录](../analysis/stream72/chip.json)包含时钟树、详细布线、寄生参数提取与逻辑等价性检查 |

## 面积和时序的统计范围

采用 Nangate45 时，4 × 16 阵列的[整机网表](stream72/README.md#21-整机综合网表)中新增面积为 **0.650608 mm²**。将加速器和共享存储控制器[分别综合](stream72/README.md#22-加速器独立综合)后相加为 **0.650088 mm²**。阵列选型统一使用整机网表，面积中计入完整宽度的存储宏。

[整机布线图](../docs/stream72/routing.png)对应完成时钟树和详细布线的设计。在 150 MHz 下提取寄生参数后，最差建立余量为 +0.226002 ns，最差保持余量为 +0.027204 ns。布局前的数值与各级宏单元的结果见[时序表](stream72/README.md#1-时钟约束与关键路径)。

## 工艺库与存储器

[map.py](stream72/map.py) 按目标选择存储器模型。公开流程使用 [Nangate45 存储器声明](stream72/memory.sv)，赛用结构检查使用[宏端口声明](stream72/cells.sv)和[分组存储器](stream72/kwt_banked_sram.sv)。赛用库的变量及检查范围见[工艺接口](stream72/README.md#5-赛用-smic40-工艺接口)。SMIC 40 nm HVT 下实测的两份 DC 报告均对应[参赛版](../docs/archive/README.md)。
