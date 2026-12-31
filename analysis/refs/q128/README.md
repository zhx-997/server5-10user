# 同一批 12 项输入下的 Q128 与 Stream24

[hhaxi 原工程](https://github.com/hhaxi/keyword_transfomer_accelerator/tree/4840d2610182dcf552ccfa6fa77e867e36b3d121/projects/ffn1/reference_sleep) · [逐层计时](../../stream24/results/matched.csv) · [同输入数值误差](../../stream24/results/matched_precision.json) · [Stream24 设计](../../../soc/stream24/README.md)

使用 hhaxi 公开的 `reference_sleep` 版本。先用其原测试台、固件和 12 组向量运行连续任务及逐项复位两种模式，再将同一批 X、W、b 转为 Stream24 的格式。两个工程都计算一次 99×64 与 64×256 的矩阵乘法并加偏置，写回同样数量的矩阵元素。

## 两条数据通路

| 项目 | Q128 | Stream24 主配置 |
|---|---|---|
| 计算阵列 | 8×8 个处理单元，每个单元同时计算两个乘积，共 128 路 | 5×16 个乘法器，共 80 路。每路轮流处理两行，分别保存部分和 |
| 调度 | Host、处理器及 DMA 经过三主设备仲裁。上一笔应答被接受时可以接收下一笔命令 | GPIOA 输入、GPIOB 握手，经原系统总线访问单端口共享 SRAM。读请求等待下一周期返回数据 |
| 装载 | 先送完整压缩输入、权重和偏置，再通过邮箱唤醒 CPU。硬件先处理尾行并在计算时加载输入 | 先按包核对四路输入并提前解码，再按 16 列装载权重。写回上一批的同时准备下一页权重 |
| 数值 | 输入、权重按 16 位整数无损传输，40 位累加，结果为 16 位、12 位小数 | 输入按层量化，11 位权重，保留累加和及偏置低位，结果为 14 位、10 位小数 |
| 私有 SRAM | 16 块 1024×16 和 36 块 128×16 | 8 块 1024×16 和 16 块 128×16 |
| 处理器与外设 | E203，ITCM 和 DTCM 各 64 KiB，Host 直接参加总线仲裁 | E203，ITCM 和 DTCM 各 256 KiB，保留原平台外设与系统译码器 |
| 完成通知 | 中断与 WFI | 电平中断与 WFI，主机确认错误后可继续提交任务 |

可从 [Q128 的总线仲裁](https://github.com/hhaxi/keyword_transfomer_accelerator/blob/4840d2610182dcf552ccfa6fa77e867e36b3d121/projects/ffn1/reference_sleep/cases/reference_sleep/rtl/kwt_bus_fabric.sv) 和 [Stream24 的总线桥](../../../soc/stream72/rtl/fc1_bridge.sv) 对照两种时序。两边均保持 32 位共享存储数据通路，各自沿用本工程的装载源和计时边界。

## 从装载开始到最后一次写应答

| 工程 | 12 项有效装载字数 | 结果字数 | 总周期 | 150 MHz 吞吐量（项/秒） |
|---|---:|---:|---:|---:|
| Stream72，原量化、16 位输出 | 81,681 | 152,064 | 535,424 | 3,361.82 |
| Stream24，4×16、原权重量化、14 位输出 | 81,681 | 133,056 | 432,392 | 4,162.89 |
| Stream24，5×16、原权重量化、14 位输出 | 81,681 | 133,056 | 403,296 | 4,463.22 |
| Stream24，5×16、11 位权重、14 位输出 | 70,939 | 133,056 | 377,362 | 4,769.96 |
| Stream24，同一硬件、逐列尺度 | 69,163 | 133,056 | 373,359 | 4,821.10 |
| Q128，8×8×2、16 位输出 | 108,978 | 152,064 | 384,082 | 4,686.50 |

装载字数只统计写入共享 SRAM 的操作数，校验和控制也占时间。Q128 以测试台的 `POWER_BEGIN` 和 `POWER_END` 为准，12 项合计 2,560,546,794,688 fs，约 384,082 拍。它的 `SOC_PASS` 另报 392,851 拍，包含主机查询完成状态。Stream24 从主机给出层号和传输参数计至共享 SRAM 接受最后一笔结果写应答，按整周期计数。

在 Q128 的输入上，Stream24 主配置的吞吐高 1.78%，第 9 和第 11 层用时更长。保留原权重量化的 80 路版本仍慢于 Q128。改变数值表示、减少传输量，是主配置取得这一结果的关键因素。

使用[逐列尺度](../../stream24/columns.md)后，Stream24 的 12 层分别比 Q128 少用 32.5 至 1,998.5 个周期，总吞吐高 2.87%。第 9 层的差距最小，分别用 31,788 和 31,820.5 个周期。这组比较中主机保留 3 KiB 的静态尺度表，硬件仍执行同一套点积和写回。

### 为什么 80 路能和 128 路接近

Q128 的主机写入和读写应答重叠得很充分。108,978 次有效装载中，有 108,942 次在接受新命令的同一周期收到上一笔应答。12 个窗口内共采样 384,088 个时钟上升沿，其中 12,328 个没有接收新命令，命令接收率为 **96.79%**。每项从下降沿开始计时、到上升沿结束，上升沿计数比经过的周期数多半个周期。计算控制器在运行状态占用 187,478 个上升沿，等待输入 X 的计数为零。

Stream24 通过原系统总线访问共享 SRAM，读一个字用两个周期，写一个字用一个周期。同一批任务中，装载写、操作数读和结果写共占用 345,873 个周期，占 91.66%。一共少装载 38,039 个字，少写回 19,008 个字。首组阵列启动比整项装载完成早 8,998 至 14,018 个周期。[逐层计数](../../stream24/results/matched.csv)中 `stream_first_mac` 对应阵列的 `launch`，`stream_load_end` 对应装载完成。

每项都有 1,622,016 次有效乘加。以完整计时窗口为分母，将有效乘加次数除以乘法器数量和周期数，Q128 为 39.59%，Stream24 为 64.47%。该比值包含主机传输、控制与写回时间。Q128 单看运行状态时为 81.11%。两套计数都使用公开 RTL 的真实事件，Q128 的命令接收率和 Stream24 的 SRAM 周期占比采用不同定义。

## 数值误差

[整数复算](operands.py)逐项验证 Q128 的 304,128 个累加结果和 152,064 个输出字，并按同样的整数 X、W、b 生成另一套硬件的向量。两边写回格式不同，分别与自己的定点模型逐字核对。

[浮点对照](precision.py)另按其 `audio_samples.json` 从 Speech Commands V2 验证集恢复输入。12 项的 76,032 个 X 元素中，有 95 个与公开整数输入相差一个 F11 最低有效位。两边均以这次重建的同一浮点输出为参考，Q128 最大单项 NRMSE 为 0.02717%，Stream24 固定尺度为 0.39392%，逐列尺度为 0.38232%。三组结果都在 3% 门槛以内。600 条输入的逐层汇总另见[本项目验证记录](../../stream24/README.md)。

## 同一工艺库的比较

复算使用 Nangate45 典型角、150 MHz、相同的综合映射参数、输入输出负载与时钟不确定度。两种设计的 16 位内部 SRAM 都按完整的 32 位公开宏计面积。Q128 的 [存储器适配](memory.sv)保留原始深度、字节掩码、同步读时序与 CPU 需要的写转发。计入 DMA、运算单元、接口及共享 SRAM 控制器的标准单元，单列原处理器和共享存储阵列。

Q128 映射后的新增面积为 0.759766 mm²，内部存储宏占 0.381144 mm²。布局前修复后的建立、保持余量分别为 +0.029233 ns、+0.030209 ns。比较整机功耗时还需考虑两边的 TCM 容量和平台外设差异。

| 相同的 12 项输入 | Q128 | Stream24 固定尺度 | Stream24 逐列尺度 |
|---|---:|---:|---:|
| 吞吐量（项/秒） | 4,686.50 | 4,769.96 | 4,821.10 |
| 新增综合面积（mm²） | 0.759766 | 0.419674 | 0.419674 |
| 整机估算功耗（mW） | 349.88 | 277.70 | 277.86 |
| 单项能耗（µJ） | 74.66 | 58.22 | 57.63 |
| 最大单项 NRMSE | 0.02717% | 0.39392% | 0.38232% |

两边均从门级仿真采集实际装载到最后一次写应答的开关活动，用 OpenROAD 对布局前的时序数据库估算功耗，并按实例重新求和。Q128 共 373,459 个实例，Stream24 共 291,072 个。逐列配置相比 Q128，吞吐高 2.87%，新增面积小 44.76%，平均功耗低 20.58%，单项能耗低 22.80%。Q128 的数值误差更小。

[Q128 的面积、时序与功耗记录](../../stream24/results/q128_ppa.json)包含 939,281 个直接标注活动的引脚。74 个外部输入、23,000 个存储宏引脚和 180 个时钟门引脚均有直接标注，10,297 个触发器均标注了至少一个输出。[Stream24 固定尺度同输入记录](../../stream24/results/matched_power.json)采用相同的观察范围和检查程序。两个设计的整机功耗均覆盖了处理器、总线和存储器。

功耗差异主要来自共享 SRAM。Q128 的公开存储器用片选区分存储体，时钟接到整组宏。Stream24 给每个存储体单独开钟。按同一套 1024×32 宏映射后，共享存储器连同控制器分别占 240.46 和 106.00 mW。按实例层次分组，Q128 的计算、仲裁和接口为 80.18 mW，Stream24 的控制桥和加速器为 49.68 mW。Stream24 的处理器与其他平台逻辑多消耗 92.94 mW，其中包含容量更大的紧耦合存储器。这几项合计，整机相差 72.01 mW。

原项目的[服务器报告](https://github.com/hhaxi/keyword_transfomer_accelerator/blob/4840d2610182dcf552ccfa6fa77e867e36b3d121/docs/results/README.md)给出的新增面积为 0.505555 mm²，SS 保持余量为 −0.17 ns。其 37.346 mW 和 7.6038 µJ 来自第 4 层一次任务的 RTL 活动估算。该页另外列出的 Z100 实板数据对应完整编码器工程。上述数据和本次 12 项门级实验分开列示。

## 复现

命令在仓库根目录执行，使用 Verilator 5.048、G++、Make、Yosys、OpenROAD 与 [Stream24](../../../soc/stream24/README.md) 所列 Python 环境。第三方工程保留原始 Git 提交及文件清单，源文件不随本仓库分发。

```bash
set -euo pipefail
git clone -c core.autocrlf=false --filter=blob:none --sparse https://github.com/hhaxi/keyword_transfomer_accelerator.git build/hhaxi
git -C build/hhaxi switch --detach 4840d2610182dcf552ccfa6fa77e867e36b3d121
git -C build/hhaxi sparse-checkout set projects/ffn1/reference_sleep
src=build/hhaxi/projects/ffn1/reference_sleep/cases/reference_sleep
out=build/q128
bash analysis/refs/q128/run.sh build/hhaxi "$out"
python3 -B analysis/refs/q128/operands.py "$src" "$out/w11" --weight-bits 11
build/rtl24/sim +FW=build/rtl24/fw.hex +VEC="$out/w11" +FIRST=0 +LAYERS=12 \
  +MODE=3 +PERIOD=3 | tee build/rtl24/q128.log
python3 -B analysis/refs/q128/compare.py "$src" "$out" build/rtl24/q128.log --rows 5 --dest "$out/matched"
"$KWT_PYTHON" -B analysis/refs/q128/precision.py "$src" build/commands "$out/w11" \
  "$out/matched_precision.json" --weight-bits 11
bash analysis/refs/q128/map.sh build/hhaxi "$out/soc"
python3 -B analysis/refs/q128/evidence.py "$out"
bash analysis/refs/q128/gate.sh build/hhaxi "$out/soc" "$out/power"
python3 -B analysis/refs/q128/evidence.py "$out" --out "$out/ppa.json"
```
