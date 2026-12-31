# 开源加速器复现记录

## 四种开源架构怎么分配计算和访存

| 设计 | 关键做法 | 复现结果和适用范围 |
|---|---|---|
| [hhaxi Q128](q128/README.md) | 8×8 个处理单元同时处理两个特征。主机、CPU 和 DMA 共用仲裁器，接收应答时能接收下一条命令 | 对方的 12 项 FC1 任务中，96.79% 的上升沿接收了新命令。150 MHz 下为 4,686.50 项/秒，最大单项误差 0.02717% |
| [30248 决赛版](finals30248/README.md) | 5×16 路配对乘法，按行和列校正，再以逐列尺度量化成 12 位结果 | 原引擎在带等待的测试台上连续完成 14 项。作者报告整机 2,846.30 项/秒。12 个同输入样本中有 11 个误差小于 Stream24 固定尺度 |
| [MGPR](mgpr_audio_soc.csv) | 按列组连续存放权重和偏置，一组到齐后即可运算，下一组可继续装载 | 本项目语音组重编码后装载 126,657 个字，共 544,958 周期，折合 3,303.01 项/秒，最大单项误差 0.010579% |
| [KWT-Stream-Engine](kse_soc.csv) | 装载器根据已返回的应答更新可读范围。中间结果留在片内，连续执行 12 层编码 | 两份公开整机镜像均为 163,345 周期，包含 12 层编码器。单次 FC1 的吞吐量不能直接从这两份整网记录得出 |

本项目保留 32 位 System Bus 和 GPIO 装载通路。采用 [Stream24 逐列尺度](../stream24/columns.md)时，80 路乘法器在 Q128 的 12 项输入上达到 4,821.10 项/秒，相比 Q128 少传输 39,815 个输入字。在本项目语音组上达到 4,836.16 项/秒。两组输入、各自的装载路径和计时边界详见上表链接。

在同一套 Nangate45 典型角上，Q128 和 Stream24 的新增面积分别为 0.759766 和 0.419674 mm²。用 Q128 的 12 项任务采集门级开关活动，两者整机平均功耗估算为 349.88 和 277.86 mW。30248 的公开模块另行映射得到 0.427929 mm²，原参赛平台和功耗模型没有包含在该工程中。

以下各节说明 MGPR 和 KWT-Stream-Engine 的原始记录，以及它们对 Stream72 的参数组织和应答设计的影响。

[验证目录](../README.md) · [Stream72 装载器](../../soc/stream72/rtl/fc1_loader.sv) · [计算控制器](../../soc/stream72/rtl/fc1_data.sv)

| 记录 | 对应输入 | 任务范围 |
|:---|:---|:---|
| [mgpr_soc.csv](mgpr_soc.csv) | 固定组 `worst`，从原始 F11 输入重编码 | 12 项 MGPR 整机 FC1 任务 |
| [mgpr_audio.csv](mgpr_audio.csv) · [mgpr_audio_soc.csv](mgpr_audio_soc.csv) | 与 Stream72 相同的 12 组浮点操作数 | 前者列出量化误差和装载量，后者记录 E203 整机周期 |
| [kse_soc.csv](kse_soc.csv) | KSE 自带的两份整机镜像 | 每项均计算完整的 12 层编码器 |

三种 Stream72 阵列在相同接口下的选型实验见[本项目的验证记录](../stream72/README.md#固定任务的阵列对照)。

分组计算需要同时满足两个条件。当前列组的权重和偏置必须齐备，对应的写请求也必须全部完成。MGPR 的参数组织和 KWT-Stream-Engine 的装载进度控制分别为这两个环节提供了参考。

## 1. MGPR 的参数组织与写应答

MGPR 按列组连续存放权重和偏置。Stream72 采用相同的分组原则，先传输各列组共用的输入矩阵 X，随后每包传输 16 列权重和对应的 16 个偏置。

MGPR 的[整机仲裁器](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/complete_soc/ffn_ag_mgpr/kwt_sysbus_masters.sv)最多能记录 3,168 个输入字。按 MGPR 的格式重新编码后，`worst` 的输入矩阵占 2,203 至 2,547 个字，`base` 占 3,255 至 3,465 个字，超过仲裁器上限。

独立加速器测试覆盖两套固定输入的全部 24 项任务。[测试台](mgpr_tb.sv)将实际完成量送至 12 位进度端口，并通过 `fits_arbiter` 记录每项任务是否满足仲裁器限制。在这两套固定输入中，只有 `worst` 的 12 项任务能使用原仲裁器和驱动完成 E203 整机测试。

MGPR 的共享存储器可在接收写命令的上升沿给出应答。存储器完成写入和写回端收到应答是两个不同的观测点。以第 0 层为例，[整机记录](mgpr_soc.csv)中的 `last_commit` 为第 44,490 个周期，`last_ack` 为第 44,491 个周期，两者相差一个周期。

## 2. KWT-Stream-Engine 的装载进度控制

总线接受写请求后，写应答可能延迟多个周期返回。KWT-Stream-Engine（KSE）以写应答为准更新装载进度。[总线测试](kse_bus.sv)连续执行四次不同长度的装载，其中一次长度为零。测试期间并发读回数据，每次更新进度时核对已收到应答的字数。

Stream72 为各路码流分配固定地址区间，当前包的有效长度不影响下一包的首址。读端通过 `x_done` 判断输入矩阵是否写入完成，通过 `panels` 确定可读取的参数组数。

## 3. 验证范围与实测结果

| 设计与入口 | 复现输入 | 实际检查 |
|---|---|---|
| [MGPR](https://github.com/gugugugg/kwt-e203-ffn/tree/3980a38a1234db54f3e9405fe5410693a52cde05) · [原始计算核](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/rtl_sources/ffn_ag_mgpr/encoder/kwt_threebank_core.sv) | 原仓库点积向量，以及本仓库 `worst` 和 `base` 的 24 组 X、W、b | 早期点积 228 组通过。原版加速器含压缩源解码、流水阵列和输出仲裁，304,128 个 32 位结果字与该设计的定点参考一致 |
| [KWT-Stream-Engine](https://github.com/XR097/KWT-Stream-Engine/tree/a77db036aa4394c43329c1686f6f2373adab7165) · [计算引擎](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/rtl/kse/kse_top.sv) | 发布的两份输入、参数流和 12 层输出 | 逐层核对全部 152,064 字节，再核对每个样本最后一层和独立的最终输出。每层消耗 1,646 行参数，输出 1,584 个字 |
| [KSE 装载器](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/tb/kse_soc/kse_param_loader.sv)与原单端口总线 | 连续装载 4,096、79,008、0、1,031 个字，中间不复位 | 每次发布进度前检查写应答，边装载边读回 84,135 个字。覆盖 11,207 拍读应答停顿、起始地址回退及零长度任务 |

所选 MGPR 版本未附完整任务镜像。[转换脚本](mgpr_vectors.py)从本工程还原 F11 输入 X，从预训练检查点提取浮点权重和偏置，再调用 MGPR 的 `convert.py` 和定点参考模型。测试台通过同一同步端口交替发出装载和计算请求，逐地址检查读取进度、写掩码、漏写和重复写入。

### 3.1 E203 整机验证

**MGPR** 采用[原工程的启动程序、驱动和整机测试台](mgpr_soc.py)。处理器、256 KiB 指令存储器、256 KiB 数据存储器及启动 ROM 使用蜂鸟 E203 的公开仿真实现。共享和局部 SRAM 采用 KSE 提供的同规格单端口行为模型。仿真开始时逐字核对 116 个 64 位固件字，随后由处理器执行程序。`worst` 的 12 项任务合计装载 124,408 个字，收到 152,064 个结果写应答，共耗时 **537,924 个周期**。所有读回结果均与 MGPR 定点模型一致。

**KSE** 使用原工程的 E203 子模块、固件、参数装载器和两份整机镜像。[整机测试台](kse_system.sv)在处理器写入启动标志后开始装载。每项依次传入 1,584 个输入字和 79,008 个参数字，同时检查 DMA 是否提前读取尚未写入的地址。12 次层命令及其完成事件全部到达后，测试台核对处理器的结束标志和存储器中的 6,336 字节。两份[整机记录](kse_soc.csv)从装载器首次握手到处理器写入完成标志均为 **163,345 个周期**。

MGPR 的单项任务为一次 FC1 计算，KSE 的单项任务覆盖完整的 12 层编码器。两者的工作量、装载方式和计时起点不同。[Stream72 阵列对照](../stream72/README.md#固定任务的阵列对照)统一使用同一套整机测试台和 24 项固定任务。

### 3.2 固定输入的装载量与写应答时序

MGPR 与 Stream72 的 `worst` 测试采用同一组原始输入。两种设计的量化和编码方式不同，因此实际传输的字数也不同。

| 12 层各算一次 FC1 | 装载字数 | 结果字数 | 总周期 |
|---|---:|---:|---:|
| MGPR，原测试台的主机接口 | 124,408 | 152,064 | 537,924 |
| Stream72，GPIO 送入，写入后的下一周期应答 | 76,085 | 152,064 | 683,723 |
| Stream72，GPIO 送入，与写入同周期应答 | 76,085 | 152,064 | 494,760 |

MGPR 与 Stream72 还使用了不同的驱动和装载源。为单独衡量写应答时序的影响，采用表中两组 Stream72 结果作对照。在输入、发送间隔和 4 × 16 阵列不变的条件下，同周期写应答使 12 项任务合计减少 188,963 个周期。

### 3.3 相同浮点输入下的定点误差与装载量

本组实验选取 Stream72 门级验证使用的 12 项语音任务，每层参数各用一次。[输入生成程序](mgpr_audio.py)从指定的 KWT-1 模型提取 FC1 的浮点输入、权重、偏置和输出。先用 Stream72 的定点模型重新生成 48 个文件，逐个核对[原始校验值](../stream72/accuracy.json)，再将同一组浮点操作数交给 MGPR 的量化和编码程序。

两种设计分别将定点结果还原到原数值尺度，与同一份浮点输出逐元素比较。下表的误差为 12 项任务各自计算 NRMSE 后的最大值。装载量只统计写入共享 SRAM 的输入、权重和偏置，按 32 位字计，控制字、包校验字和结果写回另计。

| 设计 | 输入及参数字数 | 结果字数 | 最大单项 NRMSE | 所在层 |
|:---|---:|---:|---:|---:|
| [MGPR](mgpr_audio.csv) | 126,657 | 152,064 | 0.010579% | 11 |
| [Stream72](../stream72/gate.csv) | 81,298 | 152,064 | 0.121680% | 0 |

MGPR 的最大单项误差较小，Stream72 少装载 45,359 个字，降幅为 35.81%。两种设计均满足本组 12 项任务的 3% 误差要求。MGPR 的输入矩阵编码后每项占 2,209 至 2,562 个字，均在原仲裁器的计数范围内。独立加速器与 E203 整机分别写回 152,064 个结果字，均与 MGPR 定点模型一致。

| 整机测试 | 装载接口 | 计时起点 | 计时终点 | 12 项总周期数 |
|:---|:---|:---|:---|---:|
| [MGPR](mgpr_audio_soc.csv) | 原测试台主机接口 | 发出首个装载字 | 共享 SRAM 写入最后一个结果字 | 544,958 |
| [Stream72](../stream72/gate.csv) | GPIO | 发送任务信息 | 收到最后一个结果字的写应答 | 532,492 |

MGPR 的 `cycles` 包含首尾两个周期，按最后一次结果写入与起始周期之差加一计算。`last_commit` 和 `last_ack` 记录的是相对起点的偏移。上述总周期数还包含两套驱动和装载接口各自的等待时间。第 3.2 节采用同一套 Stream72 测试台，单独比较写应答时序的影响。

## 4. 复现命令

从仓库根目录开始，先准备 Git、Python 3、NumPy 1.23 或更新版本、Icarus Verilog、Verilator、G++、Make 和 RISC-V 裸机 GCC。独立加速器使用 Verilator 5.032，下面两项整机测试使用 5.048。MGPR 自研部分采用 MIT，KSE 和 E203 采用 Apache-2.0，第三方文件以各自声明为准。

```bash
set -euo pipefail
mkdir -p build/refs/scratch
export TMPDIR="$PWD/build/refs/scratch"
git clone --filter=blob:none --sparse https://github.com/gugugugg/kwt-e203-ffn.git build/refs/mgpr
git -C build/refs/mgpr switch --detach 3980a38a1234db54f3e9405fe5410693a52cde05
git -C build/refs/mgpr sparse-checkout set rtl tb/rtl numeric build/rtl/vectors \
  build/optimization/complete_soc/ffn_ag_mgpr build/optimization/rtl_sources/ffn_ag_mgpr \
  build/optimization/firmware/ffn_trb_threebank/input-files
git clone https://github.com/XR097/KWT-Stream-Engine.git build/refs/kse
git -C build/refs/kse switch --detach a77db036aa4394c43329c1686f6f2373adab7165
git -C build/refs/kse submodule update --init third-party/e203
(
  cd build/refs/mgpr
  iverilog -g2012 -I build/rtl/vectors -s kwt_dot64_tb -o ../dot.vvp \
    rtl/kwt_requantize.sv rtl/kwt_dot64.sv tb/rtl/kwt_dot64_tb.sv
  vvp ../dot.vvp
)
bash analysis/refs/mgpr.sh build/refs/mgpr build/refs/kse build/refs/linear
bash analysis/refs/kse.sh build/refs/kse build/refs/encoder
bash analysis/refs/kse_bus.sh build/refs/kse build/refs/bus
```

整机仿真需要按[硬件说明](../../soc/stream72/README.md)准备 `build/hbird`。MGPR 使用 `mgpr.sh` 生成的 `worst` 输入。脚本保留原测试台对指令存储器端口的写入，`--public-flat-rw` 使仿真器保留每个周期的装载地址和数据变化。

```bash
python3 -B analysis/refs/mgpr_soc.py build/refs/mgpr build/refs/kse \
  build/hbird build/refs/linear build/refs/mgpr_soc
bash analysis/refs/kse_system.sh build/refs/kse build/refs/kse_soc
```

MGPR 以 `MGPR_SOC_PASS` 结束。KSE 分别启动两次仿真，样本编号 0 和 2 各打印一次 `KSE_SOC_PASS`。每次都要核对 80,592 笔读、1,584 笔写以及相应的 82,176 笔 DMA 应答。

### 4.1 语音输入与浮点参考结果

按[语音样本与定点精度验证步骤](../../soc/stream72/README.md)准备 `build/commands` 和 KWT-1 的 Python 3.8 环境。在该环境下生成两种设计的输入，用前文编译的独立加速器核对 MGPR 的定点输出。

```bash
python3 -B analysis/refs/mgpr_audio.py build/refs/mgpr build/commands build/refs/speech
build/refs/linear/obj/Vmgpr_tb +VEC="$PWD/build/refs/speech/audio"
cmp analysis/refs/mgpr_audio.csv build/refs/speech/audio.csv
```

整机仿真使用前文的 Verilator 5.048 和 NumPy 1.23 或更新版本。保留 MGPR 原有的仲裁器、驱动和启动程序，切换至 `audio` 输入，并核对两次构建的固件。

```bash
python3 -B analysis/refs/mgpr_soc.py build/refs/mgpr build/refs/kse \
  build/hbird build/refs/speech build/refs/mgpr_audio_soc --suite audio
cmp build/refs/mgpr_soc/firmware.bin build/refs/mgpr_audio_soc/firmware.bin
cmp analysis/refs/mgpr_audio_soc.csv build/refs/mgpr_audio_soc/soc.csv
```
