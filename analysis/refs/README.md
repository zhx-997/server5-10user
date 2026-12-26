# MGPR 和 KWT-Stream-Engine 分别解决了什么问题

[返回项目首页](../../README.md)　[Stream72 装载器](../../soc/stream72/rtl/fc1_loader.sv)　[计算控制器](../../soc/stream72/rtl/fc1_data.sv)

假设阵列已经拿到了前 16 列权重，现在能开始算吗？还要看这 16 个偏置放在哪里，以及最后一个字有没有真正写进存储器。这两个问题，分别能从下面两个工程里找到可以借鉴的做法。

## 一、MGPR 怎样安排一组参数

MGPR 把当前列组要用的权重和偏置放在一起。这样一组传完，计算这一组所需的参数就齐了。Stream72 也采用这种顺序，先传一份所有列组共用的 X，随后每包传 16 列权重和 16 个偏置。

这里有个复现时容易忽略的限制。MGPR 的[整机仲裁器](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/complete_soc/ffn_ag_mgpr/kwt_sysbus_masters.sv)最多能记录 3,168 个输入字。用本仓库的输入重新编码，`worst` 的 X 要用 2,203 至 2,547 个字，`base` 则要用 3,255 至 3,465 个字。后一套已经超出这个范围。

所以这里分两步测。先让两套输入都经过加速器，[测试台](mgpr_tb.sv)把实际完成量送到 12 位进度端口，每项打印 `fits_arbiter`。接着把能放得下的 `worst` 这 12 项交给 E203，用原仲裁器和驱动再做一次。读到 `base` 的结果时，要留意它只经过了第一步。

还有一个很容易漏掉的细节。MGPR 的共享存储器在接收写命令的上升沿就能给出写应答。以第 0 层为例，按它的测试台计数，最后一个结果在第 44,490 拍写进存储器，最后一个应答在第 44,491 拍回到写回端。中间差的一拍可以在[逐项记录](mgpr_soc.csv)里查到，分别对应 `last_commit` 和 `last_ack`。比较两种接法时，应当先确定计时信号取自哪一端。

## 二、KWT-Stream-Engine 何时允许读下一段

总线接受写请求到返回写应答，中间可能隔着好几拍。KWT-Stream-Engine（KSE）等写应答返回才更新进度。为了专门检查这一点，[总线测试](kse_bus.sv)在装载过程中同时读回数据，还连续安排了四次长度不同的装载，其中一次长度为零。每次更新进度，都对照已经收到应答的字数。

Stream72 的各路码流之间预留了地址空间。即使某一包短一些，下一包的起始地址仍然固定。因此，读端只要知道两件事，X 是否已经写好，以及有多少组参数可以读。对应到代码里就是 `x_done` 和 `panels`。

## 三、各自验证了哪些内容

| 设计与入口 | 复现输入 | 实际检查 |
|---|---|---|
| [MGPR](https://github.com/gugugugg/kwt-e203-ffn/tree/3980a38a1234db54f3e9405fe5410693a52cde05) · [原始计算核](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/rtl_sources/ffn_ag_mgpr/encoder/kwt_threebank_core.sv) | 原仓库点积向量，以及本仓库 `worst` 和 `base` 的 24 组 X、W、b | 早期点积 228 组通过。原版加速器含压缩源解码、流水阵列和输出仲裁，304,128 个 32 位结果字与该设计的定点参考一致 |
| [KWT-Stream-Engine](https://github.com/XR097/KWT-Stream-Engine/tree/a77db036aa4394c43329c1686f6f2373adab7165) · [计算引擎](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/rtl/kse/kse_top.sv) | 发布的两份输入、参数流和 12 层输出 | 逐层核对全部 152,064 字节，再核对每个样本最后一层和独立的最终输出。每层消耗 1,646 行参数，输出 1,584 个字 |
| [KSE 装载器](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/tb/kse_soc/kse_param_loader.sv)与原单端口总线 | 连续装载 4,096、79,008、0、1,031 个字，中间不复位 | 每次发布进度前检查写应答，边装载边读回 84,135 个字。覆盖 11,207 拍读应答停顿、起始地址回退及零长度任务 |

MGPR 这次公开提交里没有配套的完整任务镜像。[转换脚本](mgpr_vectors.py)从本工程还原 F11 输入 X，取出预训练检查点的浮点权重和偏置，调用 MGPR 的 `convert.py` 和它自己的定点参考。测试台通过同一个同步端口穿插装载和计算请求，逐个地址检查读取进度、写掩码以及有没有漏写或重复写。

### 让处理器实际执行驱动

**MGPR** 用[原工程的启动程序、驱动和整机测试台](mgpr_soc.py)，配合公开的蜂鸟 E203、256 KiB 指令存储器和 256 KiB 数据存储器。处理器的存储器和启动 ROM 采用 E203 的公开仿真实现。共享和局部 SRAM 用 KSE 提供的同规格单端口行为模型。仿真开始时先逐字核对 116 个 64 位固件字，随后由处理器执行程序。12 项合计装载 124,408 个字，收到 152,064 个结果写应答，共用 **537,924 拍**。读回的每一个结果文件都与 MGPR 定点模型一致。

**KSE** 用它自己的 E203 子模块、固件、参数装载器和两份整机镜像。[整机测试台](kse_system.sv)等处理器写启动标志后才开始装载。每项先后传入 1,584 个输入字和 79,008 个参数字，同时检查 DMA 有没有读到尚未写好的地址。12 次层命令和完成事件都收到后，再核对处理器的结束标志和存储器里的 6,336 字节。两份[整机记录](kse_soc.csv)从装载器第一次握手到处理器写完成标志，各相隔 **163,345 拍**。

MGPR 的一项是一个 FC1，KSE 的一项经过完整的 12 层编码器。两边的工作量、装载方式和计时起点都不同。首页比较阵列大小时，统一用 [Stream72 整机的 24 项固定任务](../stream72/commit.csv)计时。

### 同一份输入，为什么用的周期不同

如果你把 MGPR 和 Stream72 的 `worst` 日志并排打开，先看装载字数。原始输入来自同一组文件，经过各自的量化和编码以后，送上总线的数据量已经不同了。

| 12 层各算一次 FC1 | 装载字数 | 结果字数 | 总周期 |
|---|---:|---:|---:|
| MGPR，原测试台的主机接口 | 124,408 | 152,064 | 537,924 |
| Stream72，GPIO 送入，写入下一拍应答 | 76,085 | 152,064 | 683,723 |
| Stream72，GPIO 送入，写入当拍应答 | 76,085 | 152,064 | 494,760 |

有意思的是，第二行传的字更少，时间反而更长。发送端的节拍、共享存储器何时给应答，都会影响总时间。要单看应答这一个因素，就比较后两行。相同的输入、发送节拍和 4 × 16 阵列，12 项一共少用了 188,963 拍。MGPR 和 Stream72 的定点格式、驱动和装载源各有不同，上表只记录这批输入的实际运行情况。

## 四、复现命令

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

做整机测试时，先按[硬件说明](../../soc/stream72/README.md)准备好 `build/hbird`。MGPR 还要用上一条 `mgpr.sh` 命令生成的 24 份加速器输入。脚本保留原测试台对指令存储器端口的写入，`--public-flat-rw` 让逐拍变化的装载地址和数据在仿真时可见。

```bash
python3 -B analysis/refs/mgpr_soc.py build/refs/mgpr build/refs/kse \
  build/hbird build/refs/linear build/refs/mgpr_soc
bash analysis/refs/kse_system.sh build/refs/kse build/refs/kse_soc
```

MGPR 以 `MGPR_SOC_PASS` 结束。KSE 分别启动两次仿真，样本编号 0 和 2 各打印一次 `KSE_SOC_PASS`。每次都要核对 80,592 笔读、1,584 笔写以及相应的 82,176 笔 DMA 应答。
