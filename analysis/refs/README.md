# 两个公开设计的复现范围

本目录的驱动和检查器调用固定版本的上游 RTL。Stream72 自己实现了 DMA、分组协议、应答追踪、阵列调度和 SRAM 组织。两个参考设计的处理器接法及工艺报告各自独立。

| 设计与入口 | 复现输入 | 实际检查 |
|---|---|---|
| [MGPR](https://github.com/gugugugg/kwt-e203-ffn/tree/3980a38a1234db54f3e9405fe5410693a52cde05) · [原始计算核](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/rtl_sources/ffn_ag_mgpr/encoder/kwt_threebank_core.sv) | 原仓库点积向量，以及本仓库 `worst` 和 `base` 的 24 组 X、W、b | 早期点积 228 组通过。原版加速器含压缩源解码、流水阵列和输出仲裁，304,128 个 32 位结果字与该设计的定点参考一致 |
| [KWT-Stream-Engine](https://github.com/XR097/KWT-Stream-Engine/tree/a77db036aa4394c43329c1686f6f2373adab7165) · [计算引擎](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/rtl/kse/kse_top.sv) | 发布的两份输入、参数流和 12 层输出 | 逐层核对全部 152,064 字节，再核对每个样本最后一层和独立的最终输出。每层消耗 1,646 行参数，输出 1,584 个字 |
| [KSE 装载器](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/tb/kse_soc/kse_param_loader.sv)与原单端口总线 | 连续装载 4,096、79,008、0、1,031 个字，中间不复位 | 每次发布进度前检查写应答，边装载边读回 84,135 个字。覆盖 11,207 拍读应答停顿、起始地址回退及零长度任务 |

## 如何理解对照

MGPR 的原始配套任务镜像未包含在这个公开提交里。[转换脚本](mgpr_vectors.py)把本工程的 X 还原到 F11，使用来自预训练检查点的浮点权重和偏置，再调用 MGPR 的 `convert.py` 和定点参考。两种设计各自使用自己的数值规则。测试用同一个同步端口在加速器请求之间送入数据，逐地址检查读取进度、写掩码、重写、完整性及存储内容。

MGPR [整机仲裁器](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/complete_soc/ffn_ag_mgpr/kwt_sysbus_masters.sv)的输入进度计数上限为 3,168 字。`worst` 的 X 占 2,203 至 2,547 字。`base` 占 3,255 至 3,465 字，超出原仲裁器范围。[测试台](mgpr_tb.sv)按加速器 12 位进度端口提供真实完成量，逐项输出 `fits_arbiter`。两组都只测加速器边界。KSE 的两个样本经过完整编码器，计算量也与单次 FC1 不同。本文不使用这些测试的耗时推算两套原始 SoC 的比赛成绩。

Stream72 借鉴 MGPR 把当前列组的权重和偏置放在一起的做法，以及 KSE 在内存写应答后才发布进度的做法。由于本工程的各个码流之间有保留地址，用一位 X 就绪标志和一个已完成的列组计数表示进度。外部只能通过原 GPIO 引脚发送数据。[整机逐层对照](../stream72/cycles.csv)全部使用同一组 FC1 任务。

## 复现命令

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
