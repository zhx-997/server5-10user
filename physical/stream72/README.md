# Stream72 的综合、时序分析与版图

[RTL 和驱动](../../soc/stream72/README.md) · [综合与加速器版图](../../analysis/stream72/implementation.json) · [整机时序、版图与等价性检查](../../analysis/stream72/chip.json) · [36 项门级测试记录](../../analysis/stream72/gate.csv)

打开版图会看到 16 个相同的乘加列。每一列里有四个乘加单元，共用一个权重和一个偏置。版图也是按这个顺序做的。先把一列布好线，提取它的引脚位置和时序，再把 16 列、72 块单端口 SRAM 和控制逻辑放到一起，接上 32 位系统总线。

## 一、150 MHz 下，哪条路径最紧

同一份工程有三个层次的时序报告。比如要查某个乘加器内部的进位路径，就得看单列的报告。到了加速器这一层，工具只看到这个列模块的对外时序。再往外，处理器、外设和共享 SRAM 之间的路径要在整机里查。

| 对象 | 数据来源 | 建立余量 ns | 保持余量 ns |
|---|---|---:|---:|
| E203、外设、互连、加速器、TCM 和共享 SRAM | 层次网表，绑定常量和自动修复后，布局前 | +0.798737 | +0.003130 |
| 单个四路乘加列 | 时钟树、详细布线和寄生参数提取后 | +3.980073 | +0.027660 |
| 加速器及总线桥 | 16 个乘加列与 72 个 SRAM 的层次版图，提取寄生参数后 | +3.199066 | +0.028327 |
| **E203 整机** | **实际时钟树和详细布线，提取寄生参数后** | **+0.226002** | **+0.027204** |

表中四项使用 Nangate45 典型角。第一行按库里的线负载模型估计互连延迟。其余三行用 OpenRCX 提取寄生参数，再用[原始时钟约束重新分析](replay.tcl)。四项的建立和保持总负余量均为零，扇出、负载电容和转换时间检查也都通过。

整机的建立时间余量是怎么算出来的？打开 `build/chip/replay/setup.rpt`，找到终点为 `itcm_cmd_ready` 的那条路径。起点是 E203 取指单元中保存 `ifu_o_ir[9]` 的触发器。时钟周期 6.6667 ns，扣掉 0.3000 ns 的时钟不确定度，再给输出端留出 1.0000 ns，数据最晚要在 5.3667 ns 到达。实际到达时间为 5.1407 ns，前后相差约 0.2260 ns。

保持时间要看另一条路径。PWM 定时器 3 把高阈值寄存器的 `s_timer3_apb_th_hi[2]` 送到计数器的 `r_end[2]`。这次要求数据至少保持到 1.6327 ns，新的数据在 1.6599 ns 到达，晚了约 27.20 ps。两条最紧的路径都在加速器外面。

[整机约束](soc.sdc)给主时钟留出 6.666666667 ns 的周期，建立和保持不确定度分别取 0.300 ns 和 0.100 ns。常开时钟为 32.768 kHz，JTAG 时钟按 10 MHz 约束。这三个时钟域互相独立。调试模式选择脚和仿真一样固定为高电平，以便 GPIOA[30:31] 传递数据。

## 二、0.650 mm² 包含了什么

从 `fc1_bridge` 往下统计，命令寄存器、总线选择、外设接口、DMA、解码器、阵列、写回器和局部存储器都包括在内。公开库里用的是 8 块 1024 × 32 和 64 块 128 × 32 的存储宏。虽然电路只用低 16 位，一块宏占用的硅面积仍要按整块算。两种宏每块分别占 16,406.082 和 3,295.740 µm²，合计 342,176.016 µm²。

| 乘加单元数 | 加速器标准单元（µm²） | 加上 72 块局部 SRAM（mm²） | 再加共享存储控制器（mm²） | 24 项吞吐量（任务/秒） |
|---:|---:|---:|---:|---:|
| 32 | 173,543.720 | 0.515720 | 0.520177 | 2,212.79 |
| 64 | 303,453.864 | 0.645630 | 0.650088 | 3,405.09 |
| 128 | 562,207.758 | 0.904384 | 0.908841 | 3,568.89 |

以 64 路为例，Yosys 和 ABC 映射出的标准单元占 303,453.864 µm²，加上局部存储宏后是 645,629.880 µm²。写应答的逻辑在 `fc1_bridge` 外面，统计到这里还会漏掉这部分电路。

为此又单独综合了 `kwt_shared_sram`。从下一拍应答改到写入当拍应答，共享存储控制器的标准单元面积从 4,460.554 变为 4,457.628 µm²。首页把后者整个计入，包括本来就需要的分块译码和返回数据选择。两项合计 650,087.508 µm²，换算成 0.650088 mm²。复用的 512 KiB 共享存储阵列没有重复计入。

版图外框则是 1,480 µm × 1,480 µm，其中还留有走线、供电和时钟树的空间。公开 SRAM 通过 LEF 提供外形与引脚，用 Liberty 描述时序和功耗。GDS 里没有存储阵列内部的工艺图形，版图检查也只覆盖实际提供的图形。计分面积要在赛用库下按新增的逻辑和存储重新统计。

## 三、从 RTL 得到网表和版图

先按[硬件说明的第四、五节](../../soc/stream72/README.md)准备固件、两套固定向量、12 项语音任务和 `build/hbird`。回到仓库根目录，把 `ORFS_ROOT` 指向带有 `env.sh` 的 OpenROAD-flow-scripts（ORFS）安装目录。以下命令在同一个 Bash 会话中执行，路径里避开空格。

本次使用 Linux、Yosys 0.68+post（a5af9d690）、OpenROAD 26Q4-3723-ge545fa7c8a、ORFS、KLayout Python 0.30.14、Verilator 5.048、Icarus Verilog 12.0 与 RISC-V 裸机 GCC 14.2。版图和功耗复核脚本用 Python 3.11 或更高版本。

### 综合三种阵列，检查整机时序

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

### 用同一批数据检查门级网表

下面用 `hierarchical.v` 做零延迟功能仿真。测试台会检查每一笔写回的地址和数据。最后的脚本再逐项比对 RTL 与门级仿真的周期、传输字数和应答次数。按 24 项固定输入和 12 项语音输入的 RTL 记录，36 项合计应得到 1,589,733 拍、456,192 个结果字。

把三组任务的输入、权重和偏置文件逐一比较，恰好有两项完全相同。语音组第 0 层选的是静音输入，和 `worst` 第 0 层一样，两次都花了 38,826 拍。各组保留完整的 12 层，固定组和语音组分开计算吞吐量和能耗。

```bash
bash physical/stream72/gate.sh "$RUN/hierarchical.v" "$PDK" build/r4/fw.hex \
  v4.3/vec/streams build/gate
build/r4/sim +VEC=build/validation600/tasks +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12 | tee build/audio-rtl.log
build/gate/obj/Vstream_tb +VEC=build/validation600/tasks +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12 | tee build/audio-gate.log
python3 -B analysis/stream72/check_gate.py build/gate/worst.log build/gate/base.log \
  --write-ack commit --speech build/audio-rtl.log build/audio-gate.log --record build/gate.csv
```

<details>
<summary>用 Icarus 再测首页那一层</summary>

写请求和写应答可以在同一拍握手，最后一个结果就尤其容易多算或少算一拍。这里另用 Icarus Verilog 做了一次四态仿真。仍然加载同一个驱动，用同一份综合网表和 SRAM 模型，输入选 `worst` 第 0 层。

```bash
iverilog -g2012 -s stream_tb -DFC1_MAPPED -DFC1_ROWS=4 -o build/gate/check.vvp \
  soc/stream72/tb/stream_tb.sv physical/stream72/models.sv \
  build/gate/cells.v build/soc/hierarchical.v
vvp build/gate/check.vvp +VEC=v4.3/vec/streams/worst +FW=build/r4/fw.hex \
  +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=1
```

这次检查了 6,013 笔装载写、6,013 笔读和 12,672 笔结果写。两种仿真器启动固件所用的周期有差别，从开始装载算起，第一次读都在第 6,241 拍，最后一次装载写都在第 30,393 拍，最后一次结果写应答都在第 38,826 拍。

</details>

<details>
<summary>怎样判断网表里有没有组合环</summary>

Verilator 处理门级网表时，在装载器、乘法器和量化器中给出了 `UNOPTFLAT` 提示。遇到这样的提示，可以先把那条赋值语句的左右两边展开到位。比如量化器把 `rounded[24]` 复制到 `rounded[39:25]` 做符号扩展。左右两边都出现了 `rounded`，但读的是第 24 位，写的是第 25 到 39 位。

要查清这几位还有没有经过其他单元绕回来，可以把仿真用的标准单元逻辑也读进 Yosys，再逐个模块检查。下面三次结构检查均为 0 个问题，组合环数均为 0。

```bash
for top in fc1_loader kwt_mul16_pipe kwt_quantize; do
  yosys -Q -T -p "read_verilog -sv -defer build/soc/hierarchical.v; \
    read_verilog -sv build/gate/cells.v; hierarchy -check -top $top; \
    proc; flatten; check -assert; scc -expect 0"
done
```

</details>

### 先布一列，再布整个加速器

这里用两个新目录保存结果。第二条命令要读取第一条命令导出的 LEF、Liberty 和 GDS。每次都执行布局规划、单元放置、时钟树综合、全局布线与详细布线，再提取寄生参数、合并版图并检查设计规则。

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

OpenROAD 的详细布线报告 `5_route_drc.rpt` 中有 0 处违例。端口和 SRAM 输出接收端使用库内的 `ANTENNA_X1` 保护单元。全局布线过程中插入缓冲器会把原来的一条网络分开，因此插入后还要再查一次源端。

用 KLayout 打开默认的 `6_drc.lyrdb`，会看到 79 处 `WELL.4` 标记。要判断这些位置是否真的有阱间距问题，可以在同一份 GDS 上执行上面的两个 Python 脚本。

| 阱区几何的处理方法 | WELL.4 标记数 | 宽度、缺口、重叠标记总数 |
|---|---:|---:|
| 默认层次切分 | 79 | 0 |
| 展开为平面图形 | 0 | 0 |
| 层次保留，避免切开完整阱区 | 0 | 0 |

三次得到的阱区面积相同。差别出在大多边形切分后引入的边界。[完整检查脚本](check_layout.py)将层次几何的顶点上限调到 4,096，关闭按面积比切分，沿用 FreePDK45 已实现的前端、后端和天线规则。这次加速器检查的结果为 `KLAYOUT_MARKERS 0`。想单独复核阱区，可以看 [wells.py](wells.py)。

### 把加速器接回 E203，再看整机

这里有三个容易混淆的数字。按赛题给出的存储器接口综合，能数到 **104** 块 SRAM。换成公开库，网表里有 **328** 块。等到做整机布局，顶层报告却只剩下 **257** 个宏。这几个数分别是怎么来的？

| 统计位置 | 实际统计的对象 |
|---|---|
| 赛题接口，104 块 | 加速器内部 72 块，平台的共享 SRAM 和两块紧耦合存储器合用 32 块 |
| 公开库整机网表，328 块 | 加速器内部 72 块，512 KiB 共享 SRAM 用 128 块，指令和数据存储器各用 64 块 |
| 整机布局顶层，257 个宏 | 平台的 256 块存储器，外加一个已经布好线的加速器。那 72 块局部 SRAM 都在这个加速器里面 |

整机外框为 3,480 µm × 3,480 µm。[布局脚本](chip_place.tcl)把指令存储器和数据存储器分别放在左侧的上半部和下半部，中间留出处理器和时钟走线的空间。加速器在右侧，512 KiB 共享 SRAM 分布在整机的上、下两侧。

![整机上下两侧各有 64 块共享 SRAM，左侧有两组各 64 块紧耦合存储器，右侧的加速器放大后可以看到 16 个乘加列和 72 块局部 SRAM](../../docs/stream72/floorplan.svg)

左图上、下两组标着 Shared 的存储器各有 4 行，每行 16 块。每一小块为 1,024 × 32 位，也就是 4 KiB，两组合计 128 × 4 KiB = 512 KiB。左侧的 ITCM 和 DTCM 各有 8 行 8 列，容量各为 256 KiB。右图按[加速器的布局坐标](place.tcl)放大绘制，各列的权重存储器在上方，结果存储器在下方。图中只画出宏单元和外框。[TikZ 源码](../../docs/stream72/floorplan.tex)

拿一根实际的连线举例。第一次全局布线时，`g_rdata[27]` 从加速器左侧引脚到选择器的预计走线长约 322 µm。这个引脚要驱动 63.17 fF，超过 60.65 fF 的上限。给 32 位读数据各放一个[缓冲器](chip_route.tcl)后，这个引脚到缓冲器只有约 10 µm。重新做全局布线，负载电容、转换时间和扇出检查均无违例，建立和保持余量分别为 +0.145 ns、+0.045 ns。

整机要在前面的加速器版图和时序模型都生成以后再做。先用 Yosys 综合外围逻辑，保留一个 `fc1_bridge` 实例，再由 OpenROAD 读取这个模块的版图和时序信息。

```bash
python3 -B physical/stream72/map.py "$e203" "$PDK" build/outer --target chip
NUM_CORES=3 DETAIL_CORES=2 bash physical/stream72/route.sh build/chip chip build/accelerator build/outer/mapped.v
```

上面的命令从布局到全局布线用 3 个线程，从详细布线起改用 2 个。脚本在这里做了两遍详细布线。为什么还要再布一次？

全局布线给出大致经过哪些区域，详细布线才把线落到具体的金属层和轨道上，过孔的位置也随之确定。拿第一遍详细布线的结果[提取电阻和电容](reference_rc.tcl)，会看到建立时间还有 202.40 ps 余量，保持时间却有 7 个端点不满足要求。最紧的一条从触发器的 Q 端到 PWM 外设的时钟门使能端，数据早到了 13.68 ps。

还有 3 个驱动端的负载电容超限。比如 `place67326/Z` 要驱动 62.11 fF，比库中给出的 60.65 fF 多了 1.46 fF。为什么不只改这三处？把一个单元换大以后，旁边的单元有时得挪位置，别的线也可能跟着绕远。原来负载刚好压在上限附近的引脚，重新布线后也可能超限。

第二遍从同一份全局布线数据库开始，读入刚才提取的寄生参数。[修复脚本](extracted_repair.tcl)逐个看了 151,363 个驱动端，其中 701 个的负载达到各自上限的 75%。对其中 661 个换用同一逻辑功能、驱动能力更强的单元，另 40 个在源端附近加缓冲器。75% 是本次选择的修复起点，最后验收仍逐项使用库里的电容上限。

保持时间也留了一点余量。这次把修复目标定为 30 ps，第一遍有 48 个端点低于这个数，工具插入了 62 个延时缓冲器。重新放置受影响的单元，更新相应的布线路径，再做详细布线。两次的时钟约束相同。

第二遍顶层走线总长 14,245,281 µm，过孔 1,143,283 个，布线器的设计规则和天线检查都是 0 处违例。把图中的宏单元和布局脚本给定的坐标逐个对照，整机顶层最大偏移为 0.16 µm，加速器内部为 0.24 µm。

### 综合时有 15 个时钟门，布线后怎么有 278 个

举个例子，原来一只时钟门驱动一片寄存器。寄存器摆到不同位置以后，时钟树可以把这只门复制几份，分别去驱动附近的寄存器。核对这两张网表，光数时钟门的个数就对不上。要看每一份副本接的是哪一路时钟、哪一个使能信号，最后又送到了哪些寄存器。

ORFS 调用 Kepler 做逻辑等价性检查时，日志里有 `skipping output index`，有些输出被跳过了。下表采用另一次 [Yosys 检查](equivalence.tcl)的结果。给两边相同的外部输入、寄存器状态和宏单元输出，比较顶层输出以及送进寄存器和宏单元的各个输入。每个副本和原来的时钟门共用同一个门控状态，副本的时钟 CK 和使能 E 另外各比一次。因此，整机原有 52,420 个输出位，加上 263 × 2 位，一共检查 52,946 位。

| 检查对象 | 触发器个数 | 比较的输出位数 | 组合逻辑等价性 |
|---|---:|---:|---|
| 单个乘加列 | 1,238 | 2,507 | 通过 |
| 加速器及总线桥，乘加列作为宏单元 | 3,694 | 15,469 | 通过 |
| 整机顶层，加速器作为宏单元 | 11,815 | 52,946 | 通过 |

<details>
<summary>重新比较三组网表</summary>

三次比较各用自己的综合网表 `1_synth_lec.v` 和布线网表 `6_final.v`。脚本读入 Nangate45 的逻辑函数，把两边对应的输出逐位比较，再让 SAT 求解器寻找能使任意一位不同的输入。[整机流程](chip_finish.sh)用这一步替换 ORFS 内置的 Kepler 检查，证明通过以后才合并 GDS。寄存器的建立和保持时间、复位端的恢复和移除时间由时序分析另查。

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

`gold.outputs` 和 `gate.outputs` 分别列出两边的端口名。一个端口可能有多位。比如共享 SRAM 的写数据端口只有一个名字，实际要比 32 位。

</details>

### 图形有没有偏离制造网格

在这版 ORFS 里，KLayout 日志会打印 `Off-grid checks`，打开 `FreePDK45_drc.py` 却能看到下面计算网格偏差的代码被注释掉了。实际网格间距要查技术文件。`NangateOpenCellLibrary.tech.lef` 中写的是 `MANUFACTURINGGRID 0.0050`，单位为微米，换算成纳米就是 5 nm。

为此单独做了[网格检查](grid.py)。先在每个单元内部检查原始多边形的顶点，避免合并图形时丢掉中间的顶点。再查单元放到上一层时有没有偏离网格。旋转 90° 或镜像后，原来落在方格交点上的顶点仍在交点上，只要再核对平移量和阵列间距，就能逐层检查到整机。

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

### 过孔间距还要在合并后的 GDS 上查一次

左侧的外设引脚在第五层金属上。加速器内部的走线要从第四层接上来，外面的总线也可能在附近换层。把加速器和总线拆开检查，两边各自的过孔间距都可以合格。两张版图叠在一起，一边的过孔和另一边的过孔才第一次出现在同一张图里。

拿 `via4` 举例，单个过孔宽 140 nm，相邻过孔边到边的间距至少要有 160 nm。如果两个过孔的中心相差一个 280 nm 的布线间距，中间实际只剩 280 − 140 = 140 nm，还差 20 nm。为此，在加速器左边界保留一条第四层金属的禁布区，外侧留出 0.35 µm，内侧一直连到原有的禁布区。第五层引脚仍可接入。

时钟门也要查原始图形。用库里的 GDS 单独检查接触孔四周的包围量，`CLKGATE_X1` 的多晶硅和 `CLKGATE_X2` 的有源区各有一处小于 5 nm。`CLKGATE_X4`、`CLKGATE_X8` 均通过。这里保留原来的时钟和使能接线，把前两种实例换成同一库里的 `CLKGATE_X4`，再重新布线、提取寄生参数和核对时序。最终网表和 GDS 里都是 43 个 `CLKGATE_X4` 和 235 个 `CLKGATE_X8`。

整机合并后，KLayout 按 FreePDK45 的 129 类规则检查，默认报告有 244 处标记，全部属于 `WELL.4`。把同一份 GDS 的阱区展开后，间距、宽度、缺口和重叠检查都得到 0。接下来保留层次和完整的阱区多边形，再检查相同的 129 类规则，结果为 **0 处标记**。三次计算的阱区面积相同。[整机记录](../../analysis/stream72/chip.json)保留了两份规则报告的分类计数和三次阱区检查的原始读数。

<details>
<summary>核对合并版图、三层时序和网表校验值</summary>

[边界检查](boundary.py)把加速器的过孔平移到整机坐标系下，分别检查加速器内部、外围、两者之间及合并后的间距。脚本还把实际使用的时钟门逐层与原始单元库对照。下面的命令沿用前面的目录。先执行上面的三组网表比较和网格检查。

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

## 四、每项任务消耗多少能量

有一组数据能说明为什么赛题要看单任务能耗。`base` 的整机平均功耗比 `worst` 低了约 2.74 mW，算一项任务反而多用了约 18.08 µJ。两组各有 12 项，`base` 多装载了 9,348 个字，执行时间也更长。

| 输入 | 任务数 | 总周期 | 平均每项用时（µs） | 整机平均功耗（mW） | 平均每项能耗（µJ） |
|:---|---:|---:|---:|---:|---:|
| `worst` | 12 | 494,760 | 274.87 | 503.43 | 138.38 |
| `base` | 12 | 562,481 | 312.49 | 500.68 | 156.46 |
| 两套固定输入合计 | 24 | 1,057,241 | 293.68 | 501.97 | 147.42 |
| 语音任务 | 12 | 532,492 | 295.83 | 501.83 | 148.46 |

上表按 150 MHz、Nangate45 典型角和综合阶段的线负载模型估算。[原始统计](../../analysis/stream72/power.json)里保留了 350,456 个单元的汇总结果、工具报告的数值及两者的差值。两套固定任务合计，328 个存储宏占 423.75 mW，约为整机的 84.42%。其中共享 SRAM 约占 239.26 mW。因此，换用不同工艺或存储宏时，需要把对应的模型也一起换掉再算。

整理报告时还会碰到另一份功耗数据。OpenROAD 做整机电源网络检查时没有读入这三组 SAIF，按默认活动率传播了 50 次仍未收敛，日志给出了 `STA-2402`。因此这里从那份报告只取 VDD 和 VSS 的连通性。上表和首页采用的是本节按实际任务采集的开关活动。

### 如何取得这张表里的数据

读功耗报告时，先看活动文件记录了哪段时间。[整机测试台](../../soc/stream72/tb/stream_tb.sv)从 GPIO 发出任务信息开始计时，直到共享 SRAM 应答最后一个结果字的那个周期结束。两项之间暂停记录，这样就能把固件启动、任务前清零和事后检查排除在外。每项的参数传输、CPU 调度、总线等待和写回都计入其中。

[采集程序](activity.cpp)按仿真时间精度把时钟周期取为 6,666,666 fs，逐项检查活动时间是否为整数拍。换算实际的吞吐量和能耗时使用 150 MHz。Verilator 5.048 从综合网表采集开关活动，保存成 SAIF 文件。OpenROAD 把活动映射到同一份网表经时序修复后得到的设计数据库。

```bash
bash physical/stream72/gate_activity.sh build/soc "$PDK" build/r4/fw.hex \
  v4.3/vec/streams build/power build/validation600/tasks
python3 -B analysis/stream72/check_gate.py build/power/worst.log build/power/base.log \
  --speech build/audio-rtl.log build/power/audio.log --record build/power/gate.csv
cmp build/gate.csv build/power/gate.csv
python3 -B analysis/stream72/energy.py build/power build/soc build/power.json \
  --implementation build/implementation.json --gate build/power/gate.csv
```

`total.rpt` 给出整机和各类单元的功耗，`memories.rpt` 逐块列出 328 个存储宏。计算每项平均能耗时，把这套输入的平均功耗乘以总运行时间，再除以 12。两套固定输入的执行时间不同，合并计算时用各自的时长加权。

自己核对报告时，可能会发现各类功耗相加，末几位和工具给出的总计有出入。可以看一下 OpenSTA 的[累加过程](https://github.com/The-OpenROAD-Project/OpenSTA/blob/ff625de5abdf33e1e771495e7a44aadcb1c8ba68/power/Power.cc#L513-L532)和[功耗数据类型](https://github.com/The-OpenROAD-Project/OpenSTA/blob/ff625de5abdf33e1e771495e7a44aadcb1c8ba68/include/sta/PowerClass.hh#L91-L108)。分组和整机分别用单精度累加，顺序不同就会产生舍入差异。[能耗脚本](../../analysis/stream72/energy.py)从 `instances.rpt` 逐个核对单元，分别用 `math.fsum` 累加内部功耗、开关功耗和漏电功耗，再用三者之和算能耗。结果文件中保留了原报告的总计和两种加总方式的差值。

<details>
<summary>怎样检查活动文件映射到了哪些引脚</summary>

在 `coverage.rpt` 中，`saif` 是从文件直接读到活动的引脚数，`unannotated` 是没有直接标注的引脚数。后者包括时序修复添加的缓冲器和常量驱动。估计功耗时，工具还要根据单元功能和电路连接传播活动。读这两个数时，可以接着检查外部输入和触发器输出，这两处决定了组合逻辑从哪里取得活动信息。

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

## 五、换到赛题指定的 SMIC40 工艺

`--target contest` 使用项目保存的标准端口定义，检查 8 个 RAMSP1024X16、64 个 RAMSP128X16、24 个 RAMSP8KX32、8 个 RAMSP4KX64。前两项构成新增存储，后两项组成共享 SRAM 和两个 TCM。计数在综合及展开层次后执行，要求 0 个组合强连通分量并通过结构检查。处理器上游的看门狗保留原异步复位反馈，平台移植时需核对复位脉冲及恢复和移除时间。

[Design Compiler 脚本](contest_dc.tcl)使用 `STREAM72_PATHS` 指定的私有库路径配置和 `STREAM72_LISTS` 指定的源文件清单目录。清单应在获授权的运行环境中生成，`sources.f` 不包含端口声明或公开库模型。脚本按原项目的 HVT、慢快角、Milkyway 和 TLU+ 组合准备，未在赛用服务器执行。仓库只提供可公开的 RTL、测试、约束和统计记录。
