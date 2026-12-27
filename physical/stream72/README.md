# Stream72 的综合、时序分析与版图

[RTL 和驱动](../../soc/stream72/README.md) · [综合与加速器版图](../../analysis/stream72/implementation.json) · [整机时序、版图与等价性检查](../../analysis/stream72/chip.json) · [36 项门级测试记录](../../analysis/stream72/gate.csv)

Stream72 采用分层物理设计。单个乘加列包含 4 个共享权重和偏置的乘加单元。完成单列布局布线后，提取其引脚位置和接口时序。加速器集成 16 个乘加列、72 块单端口 SRAM 及控制逻辑，整机通过 32 位系统总线与 E203 连接。

## 1. 时钟约束与关键路径

三个层次各自检查不同的时序路径。单列报告覆盖乘法器和累加器内部的进位路径。加速器报告使用列模块的接口时序，检查阵列与局部存储器、控制逻辑之间的连接。整机报告进一步覆盖处理器、外设和共享 SRAM 之间的路径。

| 对象 | 数据来源 | 建立余量 ns | 保持余量 ns |
|---|---|---:|---:|
| E203、外设、互连、加速器、TCM 和共享 SRAM | 层次网表，绑定常量和自动修复后，布局前 | +0.798737 | +0.003130 |
| 单个四路乘加列 | 时钟树、详细布线和寄生参数提取后 | +3.980073 | +0.027660 |
| 加速器及总线桥 | 16 个乘加列与 72 个 SRAM 的层次版图，提取寄生参数后 | +3.199066 | +0.028327 |
| **E203 整机** | **实际时钟树和详细布线，提取寄生参数后** | **+0.226002** | **+0.027204** |

四项分析均使用 Nangate45 典型角。布局前采用库中的线负载模型估计互连延迟。布线后使用 OpenRCX 提取寄生参数，再按[原始时钟约束复核时序](replay.tcl)。四项的建立和保持总负余量均为零，扇出、负载电容和转换时间检查均通过。

**建立时间。** 整机关键路径从 E203 取指单元中保存 `ifu_o_ir[9]` 的触发器出发，终点为 `itcm_cmd_ready`。按 `build/chip/replay/setup.rpt` 的记录，从 6.6667 ns 的时钟周期中扣除 0.3000 ns 的时钟不确定度和 1.0000 ns 的外部输出延迟，数据最晚到达时间为 5.3667 ns。实际到达时间为 5.1407 ns，建立余量约为 0.2260 ns。

**保持时间。** 最小保持余量出现在 PWM 定时器 3 内，从高阈值寄存器 `s_timer3_apb_th_hi[2]` 到计数器 `r_end[2]`。数据需保持至 1.6327 ns，新数据在 1.6599 ns 到达，保持余量约为 27.20 ps。两条关键路径均位于加速器外部。

[整机约束](soc.sdc)将主时钟周期设为 6.666666667 ns，建立和保持不确定度分别为 0.300 ns 和 0.100 ns。常开时钟为 32.768 kHz，JTAG 时钟为 10 MHz，三个时钟域按异步关系约束。调试模式选择引脚与仿真配置一致，固定为高电平，使 GPIOA 的第 30、31 位用于数据传输。

## 2. 映射面积与统计范围

`fc1_bridge` 的面积包括命令寄存器、总线选择逻辑、外设接口、DMA、解码器、乘加阵列、写回器和局部存储器。公开库提供 1024 × 32 和 128 × 32 两种存储宏，单块面积分别为 16,406.082 和 3,295.740 µm²。设计分别使用 8 块和 64 块，每块仅使用低 16 位，面积按完整宏单元计入，合计 342,176.016 µm²。

| 乘加单元数 | 加速器标准单元（µm²） | 加上 72 块局部 SRAM（mm²） | 再加共享存储控制器（mm²） | 24 项吞吐量（任务/秒） |
|---:|---:|---:|---:|---:|
| 32 | 173,543.720 | 0.515720 | 0.520177 | 2,212.79 |
| 64 | 303,453.864 | 0.645630 | 0.650088 | 3,405.09 |
| 128 | 562,207.758 | 0.904384 | 0.908841 | 3,568.89 |

以 64 路阵列为例，Yosys 和 ABC 映射的标准单元占 303,453.864 µm²，加上局部存储宏后为 645,629.880 µm²。写应答逻辑位于 `fc1_bridge` 之外，因此另行综合共享存储控制器 `kwt_shared_sram`。

共享存储控制器采用延迟一个周期应答时占 4,460.554 µm²，采用同周期应答时占 4,457.628 µm²。首页按后者的完整面积统计，包含分块译码和读数据选择逻辑。两部分合计 650,087.508 µm²，即 0.650088 mm²。复用的 512 KiB 共享存储阵列单独统计。

加速器的版图外框为 1,480 µm × 1,480 µm，预留了信号布线、供电和时钟树空间。公开 SRAM 模型通过 LEF 描述外形和引脚，通过 Liberty 描述时序和功耗。GDS 设计规则检查覆盖已提供的工艺图形，范围不含存储阵列内部。竞赛计分面积需使用赛用库重新统计。

## 3. 综合与物理实现流程

按[硬件说明第 4、5 节](../../soc/stream72/README.md)准备固件、两套固定向量、12 项语音任务和 `build/hbird`。将 `ORFS_ROOT` 设为包含 `env.sh` 的 OpenROAD-flow-scripts（ORFS）安装目录。以下命令在仓库根目录的同一 Bash 会话中执行，工程路径不含空格。

本次使用 Linux、Yosys 0.68+post（a5af9d690）、OpenROAD 26Q4-3723-ge545fa7c8a、ORFS、KLayout Python 0.30.14、Verilator 5.048、Icarus Verilog 12.0 与 RISC-V 裸机 GCC 14.2。版图和功耗复核脚本用 Python 3.11 或更高版本。

### 3.1 阵列综合与整机时序分析

```bash
set -eo pipefail
project=$PWD
source "$ORFS_ROOT/env.sh"
cd "$project"
set -u
export PDK="$ORFS_ROOT/flow/platforms/nangate45"
export TMPDIR="$PWD/build/scratch"
mkdir -p "$TMPDIR"
export TMP="$TMPDIR" TEMP="$TMPDIR"
e203=$PWD/build/hbird/rtl/e203
test "$(git -C build/hbird rev-parse HEAD)" = 9f3e34f337f5d0a1236a285871ffa2032491617a
for rows in 2 4 8; do
  python3 -B physical/stream72/map.py "$e203" "$PDK" "build/bridge$rows" --target bridge --rows "$rows"
done
for ack in registered commit; do
  python3 -B physical/stream72/map.py "$e203" "$PDK" "build/shared_$ack" --target shared --write-ack "$ack"
done
python3 -B physical/stream72/map.py "$e203" "$PDK" build/contest --target contest
python3 -B physical/stream72/map.py "$e203" "$PDK" build/soc --target soc
export RUN="$PWD/build/soc" TOP=kwt_e203_soc_top REPAIR=1
(cd "$RUN" && yosys -ql tie.log -c "$project/physical/stream72/ties.tcl")
openroad -no_init -no_splash -threads 2 -exit physical/stream72/sta.tcl | tee "$RUN/sta.log"
test ! -s "$RUN/coverage.rpt"
test ! -s "$RUN/limits.rpt"
```

Yosys 给函数内部的临时信号编号，避免将源文件路径带进活动文件。先写出层次网表 `hierarchical.v`，再展开层次统计存储器和标准单元。原处理器的 ITCM 错误返回和取指复位标志的 D 输入固定为零。综合后用 `hilomap` 和 `repair_tie_fanout` 连接常量驱动，再插入缓冲器并调整单元尺寸。修复后的网表、约束和设计数据库分别是 `buffered.v`、`buffered.sdc` 和 `buffered.odb`。

### 3.2 门级功能仿真

零延迟门级仿真使用层次网表 `hierarchical.v`。测试台检查每笔写回的地址和数据，脚本逐项比对 RTL 与门级仿真的周期数、传输字数和应答次数。24 项固定任务和 12 项语音任务共用 1,589,733 个周期，写回 456,192 个结果字。

语音组第 0 层采用静音输入，与 `worst` 第 0 层的输入、权重和偏置完全相同，两次均耗时 38,826 个周期。各组保留完整的 12 层，固定任务和语音任务分别计算吞吐量和能耗。

```bash
bash physical/stream72/gate.sh "$RUN/hierarchical.v" "$PDK" build/r4/fw.hex \
  v4.3/vec/streams build/gate
build/r4/sim +VEC=build/validation600/tasks +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12 | tee build/audio-rtl.log
build/gate/obj/Vstream_tb +VEC=build/validation600/tasks +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12 | tee build/audio-gate.log
python3 -B analysis/stream72/check_gate.py build/gate/worst.log build/gate/base.log \
  --write-ack commit --speech build/audio-rtl.log build/audio-gate.log --record build/gate.csv
```

<details>
<summary>Icarus Verilog 四态仿真</summary>

为核对同周期写应答下的计时终点，使用 Icarus Verilog 对 `worst` 第 0 层进行四态仿真。驱动程序、综合网表和 SRAM 模型与 Verilator 仿真一致。

```bash
iverilog -g2012 -s stream_tb -DFC1_MAPPED -DFC1_ROWS=4 -o build/gate/check.vvp \
  soc/stream72/tb/stream_tb.sv physical/stream72/models.sv \
  build/gate/cells.v build/soc/hierarchical.v
vvp build/gate/check.vvp +VEC=v4.3/vec/streams/worst +FW=build/r4/fw.hex \
  +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=1
```

本次仿真检查 6,013 笔装载写、6,013 笔读和 12,672 笔结果写。两种仿真器的固件启动耗时有差异。以装载开始为计时起点，首次读请求、末笔装载写入和末笔结果写应答分别发生在第 6,241、30,393 和 38,826 个周期，两次仿真一致。

</details>

<details>
<summary>组合环检查</summary>

Verilator 对装载器、乘法器和量化器给出 `UNOPTFLAT` 提示。以量化器的符号扩展为例，电路读取 `rounded[24]`，写入 `rounded[39:25]`，同名向量的读写位段互不重叠。为检查其他单元是否构成反馈路径，Yosys 读入标准单元逻辑并分别展开三个模块。三种阵列和延迟应答对照版的三个模块均通过结构检查，组合环数为 0。

```bash
for top in fc1_loader kwt_mul16_pipe kwt_quantize; do
  yosys -Q -T -p "read_verilog -sv -defer build/soc/hierarchical.v; \
    read_verilog -sv build/gate/cells.v; hierarchy -check -top $top; \
    proc; flatten; check -assert; scc -expect 0"
done
```

</details>

### 3.3 乘加列与加速器布局布线

单列和加速器的结果分别保存在两个目录中。加速器布局使用单列导出的 LEF、Liberty 和 GDS。两级流程均包括布局规划、单元放置、时钟树综合、全局布线、详细布线、寄生参数提取、版图合并和设计规则检查。

```bash
bash physical/stream72/route.sh build/column column
bash physical/stream72/route.sh build/accelerator bridge build/column
gds=build/accelerator/results/nangate45/fc1_bridge/base/6_final.gds
python3 physical/stream72/wells.py "$gds" --report build/wells.json
python3 physical/stream72/check_layout.py "$ORFS_ROOT/flow" "$gds" build/intact.lyrdb
python3 -B analysis/stream72/measure.py --arrays build/bridge2 build/bridge4 build/bridge8 \
  --contest build/contest --soc build/soc --column build/column --bridge build/accelerator \
  --firmware build/r4/stream.bin --sta build/soc --sta-log build/soc/sta.log \
  --shared build/shared_registered build/shared_commit --gate build/gate.csv \
  --intact build/intact.lyrdb --wells build/wells.json --dest build/implementation.json
```

OpenROAD 的详细布线报告 `5_route_drc.rpt` 中有 0 处违例。端口和 SRAM 输出接收端使用库内的 `ANTENNA_X1` 保护单元。由于插入缓冲器会改变原有网络的连接关系，全局布线后还需复核源端的天线保护。

KLayout 默认报告 `6_drc.lyrdb` 中有 79 处 `WELL.4` 标记。上述两个 Python 脚本对同一份加速器 GDS 采用不同的多边形处理方式，复核阱区几何。

| 阱区几何的处理方法 | WELL.4 标记数 | 宽度、缺口、重叠标记总数 |
|---|---:|---:|
| 默认层次切分 | 79 | 0 |
| 展开为平面图形 | 0 | 0 |
| 层次保留，避免切开完整阱区 | 0 | 0 |

三次计算得到的阱区面积相同，差异来自大多边形切分时引入的边界。[完整检查脚本](check_layout.py)将层次几何的顶点上限设为 4,096，关闭按面积比切分，保留 FreePDK45 已实现的前端、后端和天线规则。加速器的复核结果为 `KLAYOUT_MARKERS 0`。[阱区检查脚本](wells.py)可独立复核上表。

### 3.4 整机集成与宏单元布局

存储宏的数量取决于工艺库提供的容量、位宽和统计层次。整机布局时，加速器以单个硬宏接入，其内部的 72 块 SRAM 计入加速器层次。

| 统计位置 | 实际统计的对象 |
|---|---|
| 赛题接口，104 块 | 加速器内部 72 块，平台的共享 SRAM 和两块紧耦合存储器合用 32 块 |
| 公开库整机网表，328 块 | 加速器内部 72 块，512 KiB 共享 SRAM 用 128 块，指令和数据存储器各用 64 块 |
| 整机布局顶层，257 个宏 | 平台的 256 块存储器，外加一个已经布好线的加速器。那 72 块局部 SRAM 都在这个加速器里面 |

整机外框为 3,480 µm × 3,480 µm。[布局脚本](chip_place.tcl)把指令存储器和数据存储器分别放在左侧的上半部和下半部，中间留出处理器和时钟走线的空间。加速器在右侧，512 KiB 共享 SRAM 分布在整机的上、下两侧。

![整机上下两侧各有 64 块共享 SRAM，左侧有两组各 64 块紧耦合存储器，右侧的加速器放大后可以看到 16 个乘加列和 72 块局部 SRAM](../../docs/stream72/floorplan.svg)

**图 1　整机和加速器的宏单元布局。** 左图上下两组共享 SRAM 各为 4 行 16 列，每块容量为 1,024 × 32 位，即 4 KiB。两组合计 128 × 4 KiB = 512 KiB。左侧的 ITCM 和 DTCM 各为 8 行 8 列，容量各为 256 KiB。右图按[加速器的布局坐标](place.tcl)放大绘制，权重存储器位于乘加列上方，结果存储器位于下方。[TikZ 源码](../../docs/stream72/floorplan.tex)

[KLayout 整机布线视图](../../docs/stream72/routing.png)显示最终 GDS 的 M2、M3 和 M5 三层金属，沿用 FreePDK45 图层文件中的配色和填充纹理。

以外设读数据线 `g_rdata[27]` 为例，从加速器左侧引脚到选择器的预计走线长约 322 µm，负载电容为 63.17 fF，超过 60.65 fF 的上限。对 32 位读数据逐位插入[缓冲器](chip_route.tcl)后，该引脚到缓冲器的距离缩短至约 10 µm。全局布线后的负载电容、转换时间和扇出检查均通过，建立和保持余量分别为 +0.145 ns 和 +0.045 ns。

整机实现依赖第 3.3 节生成的加速器版图和时序模型。Yosys 综合外围逻辑时保留一个 `fc1_bridge` 实例，OpenROAD 读取该模块的物理和时序信息。

```bash
python3 -B physical/stream72/map.py "$e203" "$PDK" build/outer --target chip
NUM_CORES=3 DETAIL_CORES=2 bash physical/stream72/route.sh build/chip chip build/accelerator build/outer/mapped.v
```

### 3.5 寄生参数提取与短路径修复

从布局到全局布线使用 3 个线程，从详细布线起使用 2 个线程。第一遍详细布线确定金属层、轨道和过孔位置。[提取电阻和电容](reference_rc.tcl)后，最差建立余量为 +202.40 ps，另有 7 个端点不满足保持时间要求。最差路径从触发器 Q 端到 PWM 外设的时钟门使能端，保持余量为 −13.68 ps。

完整的负载报告中有 3 个驱动端超限，其中 `place67326/Z` 的负载为 62.11 fF，超出库上限 1.46 fF。增大单元尺寸会改变相邻单元的位置，重新布线也会改变其他网络的电容。因此，修复范围还包括负载接近上限的驱动端。

第二遍从同一份全局布线数据库开始，读入第一遍提取的寄生参数。[修复脚本](extracted_repair.tcl)检查了 151,363 个驱动端，其中 701 个的负载达到各自上限的 75%。对其中 661 个采用驱动能力更强的同功能单元，另 40 个在源端附近插入缓冲器。75% 用于筛选修复对象，最终电容检查仍逐项采用库中规定的上限。

保持时间的修复目标设为 30 ps。第一遍有 48 个端点的余量低于该值，工具插入 62 个延时缓冲器，重新放置受影响的单元并更新布线路径。两次详细布线使用相同的时钟约束。

第二遍顶层走线总长 14,245,281 µm，过孔 1,143,283 个，布线器的设计规则和天线检查均为 0 处违例。按最终寄生参数复核 151,465 个驱动端，负载与上限之比最高为 89.95%。与布局脚本给定的坐标相比，整机顶层宏单元的最大偏移为 0.16 µm，加速器内部为 0.24 µm。

### 3.6 时钟门复制与逻辑等价性

整机综合网表包含 15 个时钟门。寄存器分布在不同区域，时钟树综合和布线优化复制了部分时钟门，使各副本分别驱动邻近的寄存器。最终网表包含 278 个时钟门，等价性检查需覆盖新增的 263 个副本。

ORFS 内置的 Kepler 检查对部分输出报告 `skipping output index`。本工程采用 [Yosys 边界等价性检查](equivalence.tcl)，对两份网表施加相同的外部输入、寄存器状态和宏单元输出，比较顶层输出及寄存器、宏单元的输入。每个副本与原时钟门采用相同的门控状态，另行比较副本的时钟 CK 与使能 E。因此，整机共比较 52,420 + 263 × 2 = 52,946 位。

| 检查对象 | 触发器个数 | 比较的输出位数 | 组合逻辑等价性 |
|---|---:|---:|---|
| 单个乘加列 | 1,238 | 2,507 | 通过 |
| 加速器及总线桥，乘加列作为宏单元 | 3,694 | 15,469 | 通过 |
| 整机顶层，加速器作为宏单元 | 11,815 | 52,946 | 通过 |

<details>
<summary>重新比较三组网表</summary>

每一级分别比较综合网表 `1_synth_lec.v` 和布线网表 `6_final.v`。脚本读入 Nangate45 的逻辑函数，逐位连接对应输出，由 SAT 求解器检查是否存在使任意一位输出不同的输入组合。[整机流程](chip_finish.sh)采用这项检查替代 ORFS 内置的 Kepler 检查，证明通过后合并 GDS。寄存器的建立和保持时间、复位端的恢复和移除时间由时序分析单独检查。

```bash
for item in column:fc1_column accelerator:fc1_bridge chip:kwt_e203_soc_top; do
  part=${item%:*}
  export TOP=${item#*:}
  export FINAL_DIR="$project/build/$part/results/nangate45/$TOP/base"
  proof="$project/build/proof/$part"
  mkdir -p "$proof"
  (cd "$proof" && yosys -ql compare.log -c "$project/physical/stream72/equivalence.tcl")
  grep -F 'SAT proof finished - no model found: SUCCESS!' "$proof/proof.log"
done
```

`gold.outputs` 和 `gate.outputs` 分别列出两份网表的端口名。位宽大于 1 的端口按位比较，例如一条 32 位共享 SRAM 写数据总线对应 32 个比较位。

</details>

### 3.7 制造网格检查

本次使用的 `FreePDK45_drc.py` 会打印 `Off-grid checks`，对应的网格检查语句已被注释。技术文件 `NangateOpenCellLibrary.tech.lef` 定义的制造网格为 `MANUFACTURINGGRID 0.0050`，即 0.005 µm 或 5 nm。

[独立网格检查](grid.py)先核对每个单元的原始多边形顶点，避免图形合并时丢失中间顶点。90° 旋转和镜像均保持网格对齐，因此层次实例还需核对平移量和阵列间距。

| GDS | 各单元定义内的多边形总数 | 偏离网格的顶点 | 偏离网格的实例变换 |
|---|---:|---:|---:|
| 单个乘加列 | 58,861 | 0 | 0 |
| 加速器及总线桥 | 338,445 | 0 | 0 |
| 整机 | 1,405,325 | 0 | 0 |

同一个单元被调用多次，表中只统计一次它内部的图形。下面检查 GDS 中第 1 到 29 层、数据类型为 0 的图形，以及各层的实例变换。

```bash
for item in column:fc1_column accelerator:fc1_bridge chip:kwt_e203_soc_top; do
  part=${item%:*}
  final="build/$part/results/nangate45/${item#*:}/base"
  python3 -B physical/stream72/grid.py "$final/6_final.gds" --report "build/$part/grid.json"
done
```

### 3.8 宏单元边界与过孔间距

加速器左侧的外设引脚位于第五层金属。内部走线由第四层接入，顶层总线也可能在引脚附近换层。分别检查两级版图只能覆盖各自内部的过孔间距，跨边界的过孔对需要在合并后的 GDS 中检查。

![KLayout 导出的加速器西侧接口，显示第二至第五层金属和层间过孔](../../docs/stream72/interconnect.png)

**图 2　加速器西侧 `g_rdata[0]` 附近的布线。** 视窗为 14 µm × 8 µm，显示 M2 至 M5 及其层间过孔。淡黄色为 M4，浅蓝色为 M5，深蓝色方块为连接这两层的 `via4`。

以 `via4` 为例，单个过孔宽 140 nm，相邻过孔边到边的最小间距为 160 nm。当两个过孔的中心相距一个布线间距（280 nm）时，实际净距仅为 280 − 140 = 140 nm，距要求还差 20 nm。为此，加速器左侧设置第四层金属禁布区，从边界外 0.35 µm 延伸至边界内 4 µm，与原有禁布区相接。第五层引脚仍可接入。

对原始标准单元 GDS 单独检查接触孔包围量时，`CLKGATE_X1` 的多晶硅和 `CLKGATE_X2` 的有源区各有一处小于 5 nm。`CLKGATE_X4`、`CLKGATE_X8` 均通过。保留原时钟和使能连接，将前两种实例替换为同一库中的 `CLKGATE_X4`，再重新布线、提取寄生参数并复核时序。最终网表与 GDS 均包含 43 个 `CLKGATE_X4` 和 235 个 `CLKGATE_X8`。

整机合并后，KLayout 按 FreePDK45 的 129 类规则检查，默认报告有 244 处标记，全部属于 `WELL.4`。把同一份 GDS 的阱区展开后，间距、宽度、缺口和重叠检查都得到 0。接下来保留层次和完整的阱区多边形，再检查相同的 129 类规则，结果为 **0 处标记**。三次计算的阱区面积相同。[整机记录](../../analysis/stream72/chip.json)保留了两份规则报告的分类计数和三次阱区检查的原始读数。

<details>
<summary>核对合并版图、三层时序和网表校验值</summary>

[边界检查](boundary.py)将加速器的过孔变换到整机坐标系，分别检查加速器内部、外围、跨界和合并后的过孔间距，并将实际使用的时钟门逐层与原始单元库对照。以下步骤依赖三组网表比较和制造网格检查的输出。[视图导出脚本](views.py)直接调用 KLayout，输入为同一份 GDS 和原始 `FreePDK45.lyp` 图层文件。

```bash
export COLUMN_DIR="$project/build/column/results/nangate45/fc1_column/base"
export BRIDGE_DIR="$project/build/accelerator/results/nangate45/fc1_bridge/base"
for item in column:fc1_column accelerator:fc1_bridge; do
  part=${item%:*}
  export TOP=${item#*:}
  export FINAL_DIR="$project/build/$part/results/nangate45/$TOP/base"
  export REVIEW_DIR="$project/build/$part/replay"
  openroad -no_init -no_splash -threads 2 -exit physical/stream72/replay.tcl | tee "build/$part/replay.log"
done
chip=build/chip
gds="$chip/results/nangate45/kwt_e203_soc_top/base/6_final.gds"
python3 -B physical/stream72/views.py "$gds" "$PDK/FreePDK45.lyp" "$chip/views"
python3 -B physical/stream72/boundary.py "$PDK/gds/NangateOpenCellLibrary.gds" "$gds" --report "$chip/boundary.json"
python3 -B physical/stream72/wells.py "$gds" --report "$chip/wells.json"
python3 -B physical/stream72/check_layout.py "$ORFS_ROOT/flow" "$gds" "$chip/intact.lyrdb"
python3 -B analysis/stream72/chip.py --outer build/outer --column build/column --bridge build/accelerator \
  --implementation build/implementation.json --cts "$chip" --grt "$chip" --chip "$chip" \
  --replay build/column/replay.log build/accelerator/replay.log "$chip/replay.log" \
  --proof build/proof/column build/proof/accelerator "$chip/proof" \
  --intact "$chip/intact.lyrdb" --wells "$chip/wells.json" --dest build/chip.json
```

</details>

## 4. 整机功耗与单任务能耗

单任务能耗取决于平均功耗和任务执行时间。两套固定输入各包含 12 项任务，`base` 比 `worst` 多装载 9,348 个字，执行时间更长。其整机平均功耗低约 2.74 mW，单任务能耗高约 18.08 µJ。

| 输入 | 任务数 | 总周期 | 平均每项用时（µs） | 整机平均功耗（mW） | 平均每项能耗（µJ） |
|:---|---:|---:|---:|---:|---:|
| `worst` | 12 | 494,760 | 274.87 | 503.43 | 138.38 |
| `base` | 12 | 562,481 | 312.49 | 500.68 | 156.46 |
| 两套固定输入合计 | 24 | 1,057,241 | 293.68 | 501.97 | 147.42 |
| 语音任务 | 12 | 532,492 | 295.83 | 501.83 | 148.46 |

上表采用 150 MHz 主频、Nangate45 典型角和综合阶段的线负载模型。[功耗记录](../../analysis/stream72/power.json)包含 350,456 个单元的逐项汇总、工具报告的数值及两者的差值。按两套固定任务的执行时间加权，328 个存储宏合计消耗 423.75 mW，约占整机功耗的 84.42%，其中共享 SRAM 占 239.26 mW。更换工艺库或存储宏时需使用相应的模型重新估算。

OpenROAD 在整机电源网络检查中采用默认开关活动率，传播 50 次后仍未收敛，日志报告 `STA-2402`。该阶段的报告仅用于核对 VDD 和 VSS 连通性。上表和首页的功耗数据均来自实际任务的门级开关活动，三组活动传播均已收敛。

### 4.1 门级开关活动采集

[整机测试台](../../soc/stream72/tb/stream_tb.sv)从 GPIO 发出任务信息开始记录，直到共享 SRAM 应答最后一个结果字的周期结束。计时范围包含参数传输、CPU 调度、总线等待和写回。任务之间暂停记录，固件启动、任务前清零和事后检查均在计时范围以外。

[采集程序](activity.cpp)按仿真精度将时钟周期设为 6,666,666 fs，逐项检查活动时长是否为时钟周期的整数倍。吞吐量和能耗按 150 MHz 换算。Verilator 5.048 从综合网表采集开关活动，保存为 SAIF 文件。OpenROAD 将活动映射至同一份网表经时序修复后生成的设计数据库。

```bash
bash physical/stream72/gate_activity.sh build/soc "$PDK" build/r4/fw.hex \
  v4.3/vec/streams build/power build/validation600/tasks
python3 -B analysis/stream72/check_gate.py build/power/worst.log build/power/base.log \
  --speech build/audio-rtl.log build/power/audio.log --record build/power/gate.csv
cmp build/gate.csv build/power/gate.csv
python3 -B analysis/stream72/energy.py build/power build/soc build/power.json \
  --implementation build/implementation.json --gate build/power/gate.csv
```

`total.rpt` 给出整机和各类单元的功耗，`memories.rpt` 列出 328 个存储宏的功耗明细。每组的平均功耗乘以总运行时间，再除以 12，即为该组的平均单任务能耗。合并两组数据时，整机平均功耗按各自的运行时长加权。

OpenSTA 对分组功耗和整机功耗分别进行[单精度累加](https://github.com/The-OpenROAD-Project/OpenSTA/blob/ff625de5abdf33e1e771495e7a44aadcb1c8ba68/power/Power.cc#L513-L532)。受[数据精度](https://github.com/The-OpenROAD-Project/OpenSTA/blob/ff625de5abdf33e1e771495e7a44aadcb1c8ba68/include/sta/PowerClass.hh#L91-L108)和累加顺序影响，两种方式的末位可能存在舍入差异。[能耗脚本](../../analysis/stream72/energy.py)从 `instances.rpt` 逐个核对单元，用 `math.fsum` 分别累加内部功耗、开关功耗和漏电功耗，再以三者之和计算能耗。

<details>
<summary>SAIF 引脚覆盖检查</summary>

`coverage.rpt` 中的 `saif` 和 `unannotated` 分别统计已直接标注和未直接标注的引脚数。后者包括时序修复新增的缓冲器和常量驱动。估算功耗时，工具根据单元功能和电路连接传播活动，因此还需核对外部输入、存储器引脚及触发器输出的标注情况。

```bash
export SOC_DB="$PWD/build/soc/buffered.odb"
export ACTIVITY="$PWD/build/power/worst.saif"
export POWER_DIR="$PWD/build/power/pins"
openroad -no_init -no_splash -threads 2 -exit physical/stream72/audit_pins.tcl
python3 -B analysis/stream72/pin_coverage.py "$POWER_DIR" build/power/pin_coverage.json
```

用 `worst` 的 12 项任务做[逐引脚检查](../../analysis/stream72/pin_coverage.json)，共 1,146,579 个引脚。696,217 个从 SAIF 直接标注，其余 450,362 个未直接标注。136 个外部输入和 35,560 个 SRAM 引脚都有直接标注。37,595 个触发器中，每一个至少有 Q 或反相输出 QN 的直接标注。

举个例子，328 块存储器每块有 32 个写数据引脚，合起来应该有 10,496 个。打开结果文件，`memory_pins` 下面的 `wd_in` 就是这一项。写掩码和读数据端也各有 10,496 个。三组输入的活动传播均已收敛。

</details>

## 5. 赛用 SMIC40 工艺接口

`--target contest` 使用项目保存的标准端口定义，检查 8 个 RAMSP1024X16、64 个 RAMSP128X16、24 个 RAMSP8KX32、8 个 RAMSP4KX64。前两项构成新增存储，后两项组成共享 SRAM 和两个 TCM。计数在综合及展开层次后执行，要求 0 个组合强连通分量并通过结构检查。处理器上游的看门狗保留原异步复位反馈，平台移植时需核对复位脉冲及恢复和移除时间。

[Design Compiler 脚本](contest_dc.tcl)使用 `STREAM72_PATHS` 指定的私有库路径配置和 `STREAM72_LISTS` 指定的源文件清单目录。清单应在获授权的运行环境中生成，`sources.f` 不包含端口声明或公开库模型。脚本按原项目的 HVT、慢快角、Milkyway 和 TLU+ 组合准备，未在赛用服务器执行。仓库只提供可公开的 RTL、测试、约束和统计记录。
