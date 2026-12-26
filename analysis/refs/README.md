# MGPR 和 KWT-Stream-Engine 分别解决了什么问题

[返回项目首页](../../README.md)　[Stream72 装载器](../../soc/stream72/rtl/fc1_loader.sv)　[计算控制器](../../soc/stream72/rtl/fc1_data.sv)

假设阵列已经拿到了前 16 列权重，现在能开始算吗？还要看这 16 个偏置放在哪里，以及最后一个字有没有真正写进存储器。这两个问题，分别能从下面两个工程里找到可以借鉴的做法。

## 一、MGPR 怎样安排一组参数

MGPR 把当前列组要用的权重和偏置放在一起。这样一组传完，计算这一组所需的参数就齐了。Stream72 也采用这种顺序，先传一份所有列组共用的 X，随后每包传 16 列权重和 16 个偏置。

这里有个复现时容易忽略的限制。MGPR 的[整机仲裁器](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/complete_soc/ffn_ag_mgpr/kwt_sysbus_masters.sv)最多能记录 3,168 个输入字。用本仓库的输入重新编码，`worst` 的 X 要用 2,203 至 2,547 个字，`base` 则要用 3,255 至 3,465 个字。后一套已经超出这个范围。

所以，两套输入都在加速器端口上测。[测试台](mgpr_tb.sv)向 12 位进度端口送入实际完成量，每一项都打印 `fits_arbiter`，说明原仲裁器能否容纳这项输入。这样可以检查解码、计算和写回。若要用原整机接收 `base`，还要解决上面的计数范围问题。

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

KSE 的一条输入要经过完整的 12 层编码器，MGPR 这里测的是单次 FC1 加速器。两边完成的工作量和计时起点都不同。首页比较阵列大小时，统一用 [Stream72 整机的 24 项固定任务](../stream72/cycles.csv)计时。

## 四、复现命令

在仓库根目录执行，需 Git、Python 3、NumPy、Icarus Verilog、Verilator 5.032、G++ 与 Make。三个上游工作目录各自保留原许可文件。MGPR 自研部分采用 MIT，KSE 和 E203 采用 Apache-2.0，第三方文件以各自声明为准。

```bash
set -euo pipefail
mkdir -p build/refs/scratch
export TMPDIR="$PWD/build/refs/scratch"
git clone --filter=blob:none --sparse https://github.com/gugugugg/kwt-e203-ffn.git build/refs/mgpr
git -C build/refs/mgpr switch --detach 3980a38a1234db54f3e9405fe5410693a52cde05
git -C build/refs/mgpr sparse-checkout set rtl tb/rtl numeric build/rtl/vectors \
  build/optimization/complete_soc/ffn_ag_mgpr build/optimization/rtl_sources/ffn_ag_mgpr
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
