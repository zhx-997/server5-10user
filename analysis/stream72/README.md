# Stream72 验证记录与复算

[验证目录](../README.md) · [硬件设计与仿真](../../soc/stream72/README.md) · [综合与版图](../../physical/stream72/README.md) · [赛题与计分](../../docs/requirements.md) · [开源工程对照](../refs/README.md)

本目录保存 Stream72 的逐项记录、汇总结果和复核脚本。CSV 中一行对应一层 FC1 计算，JSON 按测试集、硬件配置或物理设计阶段汇总。默认的同周期写应答使用 [commit.csv](commit.csv)。[cycles.csv](cycles.csv) 同时记录了延迟一周期写应答的 Stream72 和 GPIO72，按 `design` 列区分。

## 测试集与计时范围

同一份 4 × 16 整机在三个测试集上的吞吐量不同。三组均采用分组预取、同周期写应答和 150 MHz 时钟，GPIO 包内每 5 个周期传输一个 32 位字。任务从发送层号及传输参数开始，计至最后一个结果字收到写回应答。

| 测试集 | 任务的选取方式 | 总周期数 | 吞吐量（项/秒） | 汇总位置 |
|:---|:---|---:|---:|:---|
| 24 项固定任务 | `worst` 和 `base` 各执行全部 12 层 | 1,057,241 | 3,405.09 | [power.json](power.json) 的 `fixed24` |
| 12 项语音任务 | 每类选一条输入，与第 0 至 11 层一一配对 | 532,492 | 3,380.33 | [power.json](power.json) 的 `suites.audio` |
| 7,200 项语音任务 | 600 条输入分别执行 12 层 | 320,619,081 | 3,368.48 | [paired.json](paired.json) 的 `commit` |

三组中每项任务均写回 12,672 个字。压缩后的装载量随输入而变。例如，第 0 层的 `worst` 和 `base` 分别装载 6,013 和 7,171 个字。12 项语音任务用于按赛题权重比较阵列，7,200 项任务用于逐样本核对精度及两种写应答电路。

## 复核已有记录

在仓库根目录使用 Python 3.11 或更新版本执行。三条命令只读取仓库中的记录、模型权重和校验清单，使用 Python 标准库即可完成。

```bash
python3 -B analysis/stream72/verify.py
python3 -B analysis/stream72/precision.py
python3 -B analysis/stream72/compare_arrays.py check
```

| 入口 | 读取的文件 | 检查结果 |
|:---|:---|:---|
| [verify.py](verify.py) | [cycles.csv](cycles.csv)、[commit.csv](commit.csv) | 12 种 RTL 配置各 24 项，合计 288 项、3,649,536 个结果字 |
| [precision.py](precision.py) | [accuracy.json](accuracy.json)、[模型权重](../../reference/kwt/models_data_v2_12_labels/kwt1/)、[量化参数](../../reference/py/profile42.json) | 核对模型、量化参数及脚本的校验值，按平方和重算 12 层误差，输出 `INT16_F11_PASS` |
| [compare_arrays.py](compare_arrays.py) 的 `check` | 下文五份门级 CSV、[arrays.json](arrays.json)、[implementation.json](implementation.json)、[功耗](power.json)与[活动覆盖](pin_coverage.json) | 输出五组 `ARRAY_PASS` 和三项 `AUDIO_12_LOCAL`，分别对应固定任务和语音任务 |

重新生成结果时，[硬件说明第 4、5 节](../../soc/stream72/README.md#4-rtl-仿真与组件测试)列出向量生成、固件编译、RTL 仿真及语音输入导出步骤。[物理设计说明第 3、4 节](../../physical/stream72/README.md#3-综合与物理实现流程)列出网表生成、门级仿真、活动采集和 `compare_arrays.py collect` 的输入路径。

## 取数顺序与写应答

[cycles.csv](cycles.csv) 的 `design` 列区分 GPIO72 和延迟一周期写应答的 Stream72。[commit.csv](commit.csv) 记录同周期写应答的 Stream72。以 `suite=worst`、`layer=0`、`rows=4`、`period=5` 为例，选取两份表的 Stream72 行，比较 `cycles` 列。

| 写应答时刻 | 全部装载后取数（`mode=2`） | 按组取数（`mode=3`） |
|:---|---:|---:|
| 写入后的下一周期，`design=stream72` | 70,265 | 54,649 |
| 与写入同周期，`design=stream72_commit` | 60,281 | 38,826 |

下行的两次仿真只改变取数顺序，分组预取节省 21,455 个周期。右列的两次仿真只改变写应答时序，同周期应答节省 15,823 个周期。从左上角到右下角合计节省 31,439 个周期。两项改动都会影响总线等待时间，单项收益随另一项的设置而变。

记录中的 `first_read`、`load_end` 和 `cycles` 分别表示首次读取、接收末笔装载写请求和末笔结果写回应答的时刻。[单层时序图及仿真命令](../../soc/stream72/README.md#41-单层时序对照)使用下行的两次仿真。

## 固定任务的阵列对照

每份门级记录包含 24 项固定任务和 12 项语音任务。下表汇总 `worst` 和 `base` 两组固定任务。前三行均按组取数，在写入同周期应答。后两行分别改变取数顺序和写应答时刻。功耗按综合阶段的门级活动估算，新增面积从同一配置的整机网表统计，工艺为 Nangate45 典型角。

| 逐项记录 | 配置 | 总周期数 | 吞吐量（项/秒） | 每项能耗（µJ） | 新增面积（mm²） |
|:---|:---|---:|---:|---:|---:|
| [gate_r2.csv](gate_r2.csv) | 2 × 16 | 1,626,909 | 2,212.79 | 216.95 | 0.520623 |
| [gate.csv](gate.csv) | **4 × 16** | 1,057,241 | 3,405.09 | 147.42 | 0.650608 |
| [gate_r8.csv](gate_r8.csv) | 8 × 16 | 1,008,716 | 3,568.89 | 148.91 | 0.909787 |
| [gate_serial.csv](gate_serial.csv) | 4 × 16，全部装载后取数 | 1,566,710 | 2,297.81 | 215.06 | 0.650608 |
| [registered_gate.csv](registered_gate.csv) | 4 × 16，下一周期应答 | 1,433,364 | 2,511.57 | 198.11 | 0.650608 |

[arrays.json](arrays.json) 中的 `designs` 按 2、4、8 行排列，`load_then_read` 和 `registered` 分别对应最后两行。每组的 `power.fixed24` 给出上表的时间和能耗数据。`power.suites.audio` 给出另一组 12 项语音任务的数据，[效率项的分值](../../physical/stream72/README.md#43-阵列规模与效率指标)由这一组计算。

在 4 × 16 阵列上，分组预取使吞吐量提高 48.19%，单任务能耗降低 31.45%。把阵列扩展至 8 × 16，吞吐量再提高 4.81%，面积增加 39.84%，每项能耗增加 1.49 µJ。

**访存次数对吞吐量的影响。** 三种阵列首次读取共享 SRAM 的时刻逐项相同。24 项任务合计产生 161,518 次装载写入、161,518 次读取和 304,128 次结果写回。[共享存储控制器](../../soc/stream72/platform/kwt_shared_sram.sv)的写操作至少占用一个周期，读操作至少占用两个周期。合计最少 788,682 个周期，占 8 × 16 总周期数的 78.19%。计算和访存可重叠，这段时间已包含在总周期数内。

**发送节拍的影响。** 保持 4 × 16 阵列和分组预取，改用逐字握手（`mode=1`）后，24 项任务共用 2,018,804 个周期，折合 1,783.23 项/秒。该配置的 RTL 记录在 [commit.csv](commit.csv) 中。

## 精度、门级验证与物理实现

| 查阅内容 | 文件及字段 | 对应的生成或检查程序 |
|:---|:---|:---|
| 语音输入与定点误差 | [accuracy.json](accuracy.json) 的 `layers` 为逐层汇总，`validation_tasks` 为 12 项语音测试 | [accuracy.py](../../soc/stream72/accuracy.py)、[precision.py](precision.py) |
| 两种写应答的配对结果 | [paired.json](paired.json) 的 `by_layer` 按层列出两版周期与读写量 | [speech_rtl.py](speech_rtl.py)、[compare_speech.py](compare_speech.py) |
| RTL 与综合网表逐项对照 | 上表五份 CSV。按 `suite` 和 `layer` 与对应配置的 RTL 日志配对 | [check_gate.py](check_gate.py) |
| 主配置的整机功耗 | [power.json](power.json) 的 `suites`、`fixed24` 及 [pin_coverage.json](pin_coverage.json) 的引脚分类 | [energy.py](energy.py)、[pin_coverage.py](pin_coverage.py) |
| 加速器独立综合与布线 | [implementation.json](implementation.json) 的 `mapping` 和 `layout` | [measure.py](measure.py) |
| 整机综合面积 | [arrays.json](arrays.json) 各配置的 `area` 下，`blocks` 列出模块，`added_mm2` 和 `reused_mm2` 分别统计新增与复用面积 | [area.tcl](../../physical/stream72/area.tcl)、[compare_arrays.py](compare_arrays.py) |
| 整机布线、时序与逻辑等价性 | [chip.json](chip.json) 的 `extracted`、`replay` 和 `equivalence` | [chip.py](chip.py)、[等价性检查](../../physical/stream72/equivalence.tcl) |

对 550 条不同录音和 50 条静音输入逐层统计，最大 NRMSE 出现在第 4 层，为 0.111691%。两种写应答电路各完成 7,200 项 RTL 仿真，每版核对 91,238,400 个结果字。按样本号和层号配对，同周期写应答使每项任务减少 14,828 至 17,253 个周期，整批吞吐量提高 35.15%。

### 精度报告与仿真日志的对应关系

`paired.json` 的 `accuracy_sha256` 和 `arrays.json` 的 `inputs.accuracy_sha256` 均指向本目录的 [accuracy.json](accuracy.json)。配对统计采用两套原始仿真日志。按当前目录重新导出 600 份任务清单后，逐项核对了各层的输入、权重、偏置和期望输出，合计 28,800 个文件，均与仿真当时的文件逐字节一致。归档分支的精度报告对应原目录下的脚本，脚本校验值随路径调整而变化。

门级验证的语音组第 0 层与 `worst` 第 0 层使用相同的输入、权重和偏置。每种配置执行 36 次，覆盖 35 组不同的操作数。五组共执行 180 次，计 2,280,960 个结果字，逐项周期数和计算结果均与 RTL 记录相符。
