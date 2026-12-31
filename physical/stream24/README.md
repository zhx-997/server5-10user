# Stream24 的面积、时序和功耗

[设计与仿真](../../soc/stream24/README.md) · [整机测量结果](../../analysis/stream24/results/ppa.json) · [周期与精度](../../analysis/stream24/README.md)

主配置使用 5×16 的 15×11 位有符号乘法器、14 位定长输出和 24 块单端口内部 SRAM。以下结果采用 Nangate45 典型角、150 MHz 和公开的 fakeram45 宏。面积取 Yosys 映射网表，布局前时序取 OpenROAD 修复扇出、负载、转换时间及短路径之后的数据库。功耗将同配置门级仿真的 SAIF 活动标注到该数据库，采用线负载模型估算互连。

## 新增面积

| 项目 | 面积（µm²） |
|---|---:|
| 计算、缓存控制、DMA、中断和总线接口标准单元 | 230,656.580 |
| 共享 SRAM 控制器和按存储体开钟的标准单元 | 5,036.444 |
| 8 块 1024×32 输入存储器 | 131,248.656 |
| 16 块 128×32 权重存储器 | 52,731.840 |
| 新增合计 | **419,673.520** |

局部 SRAM 使用公开宏的低 16 位，面积按完整宏统计。E203、固定外设与互连、512 KiB 共享 SRAM、两块各 256 KiB 的紧耦合存储器合计复用 4.328240 mm²。整机单元及宏面积共 4.747914 mm²。

布局前最差建立和保持余量为 +0.798737 ns 和 +0.003130 ns，建立和保持总负余量均为零。约束文件为 [soc.sdc](../stream72/soc.sdc)，建立和保持不确定度分别为 0.300 ns 和 0.100 ns。

## 加速器布线后检查

独立实现的 `fc1_bridge` 包含运算阵列、24 块局部存储和总线控制桥。模块尺寸为 1,200 × 1,200 µm，外框占 1.44 mm²，包含为引脚、布线和电源留出的空间。布线后标准单元和宏面积约 0.449151 mm²。共享 SRAM 控制器在上层，首页采用整机综合时单列新增部件的面积。

第一次布线提取的电阻电容用于[短路径修复](repair_hold.tcl)。按 45 ps 保持余量检查了 297 个端点，插入 205 个缓冲器后重新详细布线。最终线长约 3,339,311 µm，过孔 1,165,083 个。OpenROAD 报告的详细布线、天线和负载违例均为零，VDD、VSS 连通。

从新进程读取最终物理数据库、原始 [150 MHz 时序约束](../stream72/stream.sdc)和最终 SPEF，按实际时钟路径复算，最差建立余量 **+3.022483 ns**，最差保持余量 **+0.044051 ns**，两者总负余量均为零。全部有负载的网络都有寄生参数。192,249 个驱动端的负载上限检查中，最大负载为库上限的 85.33%。

[Yosys 等价性检查](../stream72/equivalence.tcl)比较物理流程的输入网表 `1_synth_lec.v` 和布线输出 `6_final.v`。两边的 13,568 个触发器按类型和端口配对。时钟门从 27 个扩展到 973 个，新增 946 个副本的时钟及使能输入都纳入比较。在 28,146 个公共输入位和相同状态条件下，31,728 个输出位的组合逻辑证明通过，覆盖顶层输出及寄存器、时钟门和存储器的输入边界。

公开存储宏只有 LEF 外形、引脚和 Liberty 模型。KLayout 复核 GDS 外框为 1,200 × 1,200 µm，两个 `fakeram45` 宏类型的单元内部均为空。版图检查的范围是已提供的标准单元和实际布线几何，存储宏内部的晶体管及布线需要真实工艺视图。

KLayout 0.30.14 在同一份加速器 GDS 上执行了两次 FreePDK45 的 129 类规则。默认层次处理产生 25 个 `WELL.4` 标记。[阱区复核](../stream72/wells.py)显示三种处理方式的总面积相同，保留完整多边形和展开到平面后，间距、宽度、缺口及重叠检查均为零。用[完整多边形重查原规则](../stream72/check_layout.py)，129 类均无标记。[5 nm 制造网格检查](../stream72/grid.py)覆盖 996,449 个图形和 1,828,505 个实例变换，未发现偏离网格的顶点或变换。

## 整机能耗

12 项语音任务从输入开始装载到最后一笔结果写应答，共 376,195 个周期。活动窗口内整机平均功耗为 277.576 mW，每项平均耗时 208.997 µs，单项能耗为 58.013 µJ。

按网表实例所属模块汇总，加速器及控制桥占 49.356 mW，共享 SRAM 和控制器占 106.034 mW，E203 及两块紧耦合存储器占 105.619 mW，外设和其他顶层逻辑占 16.568 mW。下面单独提取存储宏的功耗，这些数值已包含在各模块内。

| 存储器 | Stream72（mW） | Stream24（mW） |
|---|---:|---:|
| 共享 SRAM | 239.264 | 103.143 |
| 私有 SRAM | 59.444 | 15.892 |
| ITCM | 73.996 | 51.095 |
| DTCM | 51.051 | 51.051 |

相同的语音组上，整机功耗下降约 224.26 mW，单是共享 SRAM 这一项就减少了约 136.12 mW。Stream24 只向接收当前请求的共享存储体发送时钟。局部存储、乘法级和两组累加寄存器分别开钟。新配置中内部功耗、开关功耗和漏电功耗分别为 39.946、13.977、223.653 mW。漏电占整机估算的 80.57%，因此时钟门控的进一步收益受限。分模块功耗包含各模块自身的漏电。

各组功耗按 291,072 个实例重新求和。[覆盖记录](../../analysis/stream24/results/ppa.json)中 641,499 个引脚有 SAIF 直接标注，337,197 个引脚由工具根据电路连接和逻辑传播活动。外部输入 136 个、存储器引脚 30,472 个、时钟门引脚 510 个均有直接标注，26,242 个触发器均标注了至少一个 Q 或 QN 输出。原版结果见 [Stream72 功耗](../../analysis/stream72/power.json)。

加速器布线流程的默认无激励功耗传播在 50 轮后仍未收敛，OpenSTA 报告 `STA-2402`。功耗表只采用整机门级仿真活动标注的布局前数据库，检查程序在该过程出现同类警告时会停止。

## 复现

先执行[整机仿真步骤](../../soc/stream24/README.md#复现实验)。在 Linux 下使用 OpenROAD-flow-scripts、Yosys 0.68+post、OpenROAD 26Q4、Verilator 5.048 和 Python 3.11 或更新版本。将 `ORFS_ROOT` 设为实际安装目录，在工程根目录执行。

```bash
set -eo pipefail
project=$PWD
source "$ORFS_ROOT/env.sh"
cd "$project"
set -u
export PDK="$ORFS_ROOT/flow/platforms/nangate45"
export STREAM24=14 RTL_DIR="$project/build/rtl24"
out="$project/build/ppa24"
export SOC_DB="$out/soc/buffered.odb"
bash physical/stream24/synth.sh build/hbird/rtl/e203 "$out"
bash physical/stream72/gate_activity.sh "$out/soc" "$PDK" "$RTL_DIR/fw.hex" \
  build/w11 "$out/power" build/w11/audio commit 5
export POWER_DIR="$out/power/pins" ACTIVITY="$out/power/audio.saif"
openroad -no_init -no_splash -threads 2 -exit physical/stream72/audit_pins.tcl
python3 -B analysis/stream24/check.py collect "$RTL_DIR" "$out" "$out/ppa.json" --rows 5 --bits 14
```

[赛用结构检查](../../analysis/stream24/results/contest_macros.json)得到 8 块 `RAMSP1024X16`、16 块 `RAMSP128X16`、24 块 `RAMSP8KX32` 与 8 块 `RAMSP4KX64`。其中后两类属于平台。Yosys 展开整机层次并执行 `check -assert` 和 `scc -expect 0`。生成的 `sources.f`、`includes.f` 与 `defines.f` 一同交给 [Design Compiler 脚本](../stream72/contest_dc.tcl)。实际 SMIC40 HVT 映射与功耗评估需要赛方授权工艺库，原[参赛版报告](../../CONTEST.md)对应另一套电路。

### 其他活动窗口

下列命令沿用同一份整机网表和时序数据库。先按[配置实验](../../analysis/stream24/README.md#复算)编译轮询版，并按 [Q128 复现步骤](../../analysis/refs/q128/README.md#复现)生成同输入向量。连续启动实验使用同一个编译完成的门级电路，仅替换控制采样起止时间的 C++ 主程序。

```bash
obj="$out/power/obj"
poll="$project/build/study24/poll"
bash physical/stream24/measure_window.sh "$out/soc" "$obj/Vstream_tb" "$RTL_DIR/fw.hex" \
  build/q128/w11 "$out/matched"
python3 -B analysis/stream24/window.py "$out/soc" "$obj/Vstream_tb" "$RTL_DIR/fw.hex" \
  "$RTL_DIR/q128.log" "$out/matched" "$out/matched_power.json"
bash physical/stream24/measure_window.sh "$out/soc" "$obj/Vstream_tb" "$poll/fw.hex" \
  build/w11/audio "$out/poll"
python3 -B analysis/stream24/window.py "$out/soc" "$obj/Vstream_tb" "$poll/fw.hex" \
  "$poll/audio.log" "$out/poll" "$out/poll.json" --poll
bash physical/stream24/interval.sh "$out/soc" "$obj" "$RTL_DIR/fw.hex" build/w11/audio "$out/intervals"
python3 -B analysis/stream24/window.py "$out/soc" "$obj/Vinterval" "$RTL_DIR/fw.hex" \
  "$RTL_DIR/audio.log" "$out/intervals" "$out/intervals.json" --intervals
```

### 从整机网表提取加速器

[提取脚本](extract.tcl)从门级仿真使用的 `hierarchical.v` 导出 `fc1_bridge`。独立模块有 428 个信号引脚、24 块内部 SRAM。控制桥的外设写掩码在整机中没有接收端，独立实现保留全部端口。按 [inventory.py](inventory.py) 核对，独立模块多出 4 个 INV、4 个 OAI21 和 1 个 OR2，共 7.448 µm²，状态寄存器和存储器数量保持一致。

[平台提取脚本](chip.tcl)保留原 E203、外设、系统译码器、共享 SRAM 控制器和 256 块平台存储宏，将加速器作为一个宏接回原实例。按型号逐一相加，接入整机的部分和原整机映射结果均为 232,484 个单元及宏，标准单元面积为 363,976.312 µm²。

门级仿真器按整条向量调度时，对装载器和乘加通路报告过循环依赖。另用 [Yosys 位级检查](loops.tcl)展开标注模块里的标准单元，对 Stream24 的装载器、乘加通路和 Q128 的权重解码、计算控制及乘加单元分别做组合环路检查，五处结果均为零。

```bash
SOC_SOURCE="$out/soc" TOP=kwt_e203_soc_top yosys -ql "$out/soc/loops.log" -c physical/stream24/loops.tcl
SOC_SOURCE="$project/build/q128/soc" TOP=kwt_ffn1_soc \
  yosys -ql build/q128/soc/loops.log -c physical/stream24/loops.tcl
export NUM_CORES=2 DETAIL_CORES=2
export MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=262144 MALLOC_TRIM_THRESHOLD_=131072
bash physical/stream24/route.sh "$out/soc" "$out/bridge"
bash physical/stream24/chip.sh "$out/soc" "$out/bridge" "$out/platform" "$out/chip"
python3 -B analysis/stream24/layout.py "$out/soc" "$out/bridge" "$out/platform" "$out/chip" "$out/layout.json"
```
