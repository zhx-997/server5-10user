# Stream72 综合与物理实现

[RTL 和驱动](../../soc/stream72/README.md) · [网表与版图校验值](../../analysis/stream72/implementation.json) · [36 项门级测试记录](../../analysis/stream72/gate.csv)

冻结配置为 4 行 × 16 列，64 个乘加单元，72 个内部单端口 SRAM，32 位 System Bus，定速源每 5 拍一字，按组放行。主时钟周期 6.666666667 ns，建立与保持不确定度分别为 0.300 ns 和 0.100 ns。常开域使用 32.768 kHz，JTAG 预算为 10 MHz。调试模式选择脚与整机仿真一样固定为高电平，GPIOA[30:31] 因而传递 GPIO 数据。主时钟、常开时钟和 JTAG 为三个独立时钟域。

## 实现结果

| 对象 | 数据来源 | 建立余量 ns | 保持余量 ns |
|---|---|---:|---:|
| E203、外设、互连、加速器、TCM 和共享 SRAM | 层次网表，绑定常量和自动修复后，布局前 | +0.798737 | +0.003130 |
| 单个四路乘加列 | 时钟树、详细布线和寄生参数提取后 | +3.980110 | +0.027660 |
| 加速器及总线桥 | 16 个乘加列与 72 个 SRAM 的层次版图，提取寄生参数后 | +3.199100 | +0.028327 |

三项均使用 Nangate45 典型角。建立和保持总负裕量均为零，扇出、最大电容和最大转换时间检查均为零项违例。整机布局前模型使用库线负载估计。乘加列和桥接器由 OpenRCX 从各自布线结果提取寄生参数。层次分析用四路乘加列的 Liberty 时序模型，桥接器的时序还要结合列内部检查一起看。

面积按与接口相连的 `fc1_bridge` 统计，包含命令寄存器、总线选择、PPI 接入、DMA、解码、算术、写回和全部局部宏。三个版本各使用 8 个公开 1024×32 与 64 个公开 128×32，实际只接低 16 位，按整块面积计。公开库中两个型号的面积分别为 16,406.082 和 3,295.740 µm²，合计 342,176.016 µm²。

| MAC 数 | 标准单元 µm² | 合计 mm² | 24 项吞吐，任务/秒 |
|---:|---:|---:|---:|
| 32 | 173,543.720 | 0.515720 | 2,085.77 |
| 64 | 303,453.864 | 0.645630 | 2,511.57 |
| 128 | 562,207.758 | 0.904384 | 2,527.53 |

标准单元为 Yosys 与 ABC 映射面积。版图中为走线、供电和时钟树保留了空间，加速器外框为 1,480 µm × 1,480 µm。不能把外框面积或含整机存储的总面积当作指南的新增面积。公开 SRAM 提供 LEF 和 Liberty 抽象，GDS 中没有存储阵列内部的工艺图形。赛用面积与功耗需要授权平台的标准单元和实体宏。

## 复现实验

采用 Linux、Yosys 0.68+post（a5af9d690）、OpenROAD 26Q4-3723-ge545fa7c8a、OpenROAD-flow-scripts（ORFS）、KLayout Python、Verilator 5.048、Icarus Verilog 12.0 与 RISC-V 裸机 GCC 14.2。目录名应避免空格。先按[前端命令](../../soc/stream72/README.md)准备固件、向量和 `build/hbird`，再从仓库根目录执行。环境变量 `ORFS_ROOT` 指向带有 `env.sh` 的 ORFS 安装根目录。仿真与综合各自显式装入所需的技术库。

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
python3 -B physical/stream72/map.py "$e203" "$PDK" build/contest --target contest
python3 -B physical/stream72/map.py "$e203" "$PDK" build/soc --target soc
export RUN="$PWD/build/soc" TOP=kwt_e203_soc_top REPAIR=1
(cd "$RUN" && yosys -ql tie.log -c "$project/physical/stream72/ties.tcl")
openroad -no_init -no_splash -threads 2 -exit physical/stream72/sta.tcl | tee build/sta.log
test ! -s "$RUN/coverage.rpt"
test ! -s "$RUN/limits.rpt"
bash physical/stream72/gate.sh "$RUN/hierarchical.v" "$PDK" build/r4/fw.hex \
  v4.3/vec/streams build/gate
build/r4/sim +VEC=build/validation600/tasks +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12 | tee build/audio-rtl.log
build/gate/obj/Vstream_tb +VEC=build/validation600/tasks +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12 | tee build/audio-gate.log
python3 -B analysis/stream72/check_gate.py build/gate/worst.log build/gate/base.log \
  --speech build/audio-rtl.log build/audio-gate.log --record build/gate.csv
```

Yosys 先写出 `hierarchical.v`，再展开层次复核存储器数量和单元种类。门级仿真直接使用前者，综合时序分析从同一个文件开始，使用库中的常量驱动、缓冲及尺寸优化。原处理器的 ITCM 错误返回和取指复位标志 D 输入固定为零，常量驱动由 `hilomap` 和 `repair_tie_fanout` 处理。时序修复后的结果在 `buffered.v`、`buffered.sdc` 和 `buffered.odb`。所有周期与逐字对照都采用零延迟功能仿真。

独立乘加列和加速器的物理设计使用新建输出目录。脚本自动运行综合、布局规划、放置、时钟树、全局与详细布线、寄生参数提取、GDS 合并、规则检查与抽象导出。

```bash
bash physical/stream72/route.sh build/column column
bash physical/stream72/route.sh build/accelerator bridge build/column
gds=build/accelerator/results/nangate45/fc1_bridge/base/6_final.gds
python3 physical/stream72/wells.py "$gds"
python3 physical/stream72/check_layout.py "$ORFS_ROOT/flow" "$gds" build/intact.lyrdb
python3 -B analysis/stream72/measure.py --arrays build/bridge2 build/bridge4 build/bridge8 \
  --contest build/contest --soc build/soc --column build/column --bridge build/accelerator \
  --firmware build/r4/stream.bin --sta build/soc --sta-log build/sta.log --dest build/implementation.json
```

保护单元使用库内的 `ANTENNA_X1`。第一次在端口及 SRAM 输出的接收侧连接，第二次在全局布线插入缓冲后检查源端是否仍受保护。OpenROAD 的 `5_route_drc.rpt` 检查详细布线。KLayout 使用 FreePDK45 的 FEOL、BEOL、制造网格与天线规则。默认层次计算与保留长多边形的计算各自输出报告。两次使用同一份 GDS 和同一个规则文件。对 WELL.4 另用平面展开、默认层次和保留长多边形三种表示核对面积、宽度、缺口及重叠。

## 活动与功耗

功耗统计使用的起止信号由[整机检查器](../../soc/stream72/tb/stream_tb.sv)产生。每项从 GPIO 发出任务信息起，到共享 SRAM 应答最后一个结果字所在周期结束。采集器在相邻任务之间停止累计时间，启动、任务前清零和事后检查均在窗口外。近似周期为 6,666,666 fs，仿真时检查每个窗口均为整数拍。吞吐与能耗换算使用赛题的 150 MHz。

```bash
bash physical/stream72/gate_activity.sh build/soc "$PDK" build/r4/fw.hex \
  v4.3/vec/streams build/power build/validation600/tasks
```

该命令用 Verilator 5.048 对综合网表生成 SAIF，用 OpenROAD 读取相同综合网表对应的时序修复数据库，分别输出标注数量、整机功耗和 328 个存储宏的分项。单任务能耗按总功耗乘以该套件总周期，再除以 12 和时钟频率计算。两套固定任务合并时按周期加权。单独查看 `coverage.rpt`、`total.rpt` 与工具日志，区分直接标注与活动传播。

## 赛题工艺接口

`--target contest` 使用项目保存的标准端口定义，检查 8 个 RAMSP1024X16、64 个 RAMSP128X16、24 个 RAMSP8KX32、8 个 RAMSP4KX64。前两项构成新增存储，后两项组成共享 SRAM 和两个 TCM。计数在综合及展开层次后执行，要求 0 个组合强连通分量并通过结构检查。处理器上游的看门狗保留原异步复位反馈，平台移植时需核对复位脉冲及恢复和移除时间。

[Design Compiler 脚本](contest_dc.tcl)使用 `STREAM72_PATHS` 指定的私有库路径配置和 `STREAM72_LISTS` 指定的源文件清单目录。清单应在获授权的运行环境中生成，`sources.f` 不包含端口声明或公开库模型。脚本按原项目的 HVT、慢快角、Milkyway 和 TLU+ 组合准备，未在赛用服务器执行。仓库只提供可公开的 RTL、测试、约束和统计记录。
