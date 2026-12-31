# Stream24 的逐列尺度

逐列设置权重和偏置的量化尺度，可以减少需要装载的字数。此配置沿用 [Stream24](../../soc/stream24/README.md) 的 80 个乘法器、24 块局部存储器、E203 固件和 14 位写回通路。[30248 决赛版](../refs/finals30248/README.md)在硬件里逐列重定标，Stream24 的尺度表由主机在准备参数和读回结果时使用。

## 装载字数和精度

[逐项记录](results/column_tasks.csv)包含 600 条输入的全部 7,200 项 E203 整机仿真。共用 223,784,077 周期，核对 79,833,600 个结果字、182,476,800 个矩阵元素。按 150 MHz 折算为 **4,826.08 项/秒**。与同一批任务配对，逐项比 Stream72 少用 9,582 至 15,484 个周期，比固定尺度少用 15 至 1,123 个周期。7,150 个连续启动间隔共 351,259,747 周期，含清零与握手时为 **3,053.30 项/秒**。

[逐层数值、门级活动和总线计数](results/columns.json) · [600 条分类和误差记录](results/column_cases.json) · [原配置对照](README.md)

| 每组 12 项 FC1 | 固定尺度周期 | 逐列尺度周期 | 逐列尺度吞吐量（项/秒） |
|---|---:|---:|---:|
| 本项目的语音组 | 376,195 | 372,196 | 4,836.16 |
| [Q128 发布的输入](../refs/q128/README.md) | 377,362 | 373,359 | 4,821.10 |
| 固定组 `worst` | 360,350 | 356,386 | 5,050.70 |
| 固定组 `base` | 388,864 | 384,852 | 4,677.12 |

对本项目 12 项语音任务采集门级活动，固定尺度和逐列尺度的整机平均功耗分别为 277.576、277.737 mW。逐列配置的平均功耗高约 0.06%，运行时间缩短，单项能耗从 58.013 降至 57.429 µJ，减少 1.01%。两组使用同一份 Nangate45 时序数据库。

另从第一项启动连续采集至第十二项启动。包含清零、通知和握手的 11 个间隔共 536,388 周期，折合 3,076.13 项/秒。整机平均功耗为 266.62 mW，每个间隔 86.68 µJ。固定尺度用同一方法测得 3,051.40 项/秒、87.36 µJ。

[逐层读回记录](results/column_feedback.json)选取 12 个类别各一条输入。144 次整机仿真把真实写入共享 SRAM 的 3,649,536 个结果逐层送回主机。所有样本的分类分数向量都与逐列定点软件推理相同，标签均预测正确。样本 2 的 `yes` 分数为 90.8046%。

同一层的权重和偏置转换一次即可重复使用。按层号从 0 至 11，每项装载量依次减少 190、178、148、149、98、73、19、72、80、162、238、369 个 32 位字，12 项共少 1,776 个字。两种配置 7,200 项的输入 X 校验值逐份相同。

在同一批 600 条验证输入上，逐层合并的最大 NRMSE 从 0.318995% 降至 0.310335%，最大单项从 0.482879% 降至 0.470864%。第 5、6 层的逐层误差降低，另外 10 层增加。本项目计时的 12 项中最大单项误差为 0.314488%。所有结果均未发生饱和。将全部 12 层的定点误差逐层传递，软件模型的最终分类与浮点逐条相同，正确 589 条。

赛题按误差最大的层评分。若把 12 层的全部输出放在一起，先分别对误差平方和、浮点参考平方和求和，再求比值的平方根，整体 NRMSE 从 0.234898% 增至 0.258364%。逐项比较，1,478 项误差下降，5,722 项上升。逐列配置适合优先考虑装载量和最差层误差的场景，固定尺度配置的整体误差更低，解码也更简单。

固定配置把权重从 F16 降到 11 位时，恰好位于两个码之间的值向正无穷取整。逐列配置在中点取偶数。为区分这两处变化，[舍入对照](rounding.py)沿用固定尺度，只把权重中点规则改成取偶数。

| 权重编码 | 600 条最大逐层 NRMSE | 全部输出合并 NRMSE | 12 项语音装载字数 | 12 项总周期 |
|---|---:|---:|---:|---:|
| 固定尺度，中点向正无穷取整 | 0.318995% | 0.234898% | 70,556 | 376,195 |
| 固定尺度，中点取偶数 | 0.321468% | 0.235985% | 70,556 | 376,195 |
| 逐列尺度，中点取偶数 | 0.310335% | 0.258364% | 68,780 | 372,196 |

只改舍入时，196,608 个权重码中有 3,124 个变化。12 项的装载字数、读写数和耗时逐项相同。两种取偶舍入的配置之间，逐列尺度共节省 3,999 个周期。

## 如何还原每个输出值

[尺度表](../../reference/stream24_scales.npy)含 12×256 个无符号字节，有效数据 3 KiB。每层 256 字节与该层参数一同保存在主机上，不经过 GPIO 传输。记第 `j` 列的表项为 `c`，取 `m = 512 − c`，对应比例 `s = m/512`。每列的 99 个输出共用此比例。

1. 输入 X 继续使用原来的 F11 编码、逐层移位与四路 Rice 码流。
2. 将原冻结权重的 F16 码值乘以 `m/16384` 后取整，得到 11 位权重码。将原 F27 偏置码乘以 `s` 后取整。两次舍入均取最近整数，中点取偶数。
3. 电路按原顺序完成全部点积、加偏置和舍入。每项仍写回 11,088 个字。硬件中每个结果仍是独立的 14 位有符号数。
4. 主机读回该列的整数 `q` 后，以 `q / (2m)` 还原实数。固定尺度的 F10 读回程序只适合原配置，使用逐列参数时必须同时保留表和层号。

计时与功耗从装载开始至最后一次结果写应答。和固定尺度配置一样，主机在计时前准备操作数，计时后将整数结果还原为实数。若后续模块需要在片内处理实数尺度，需要额外的尺度存储与换算通路。

## 尺度如何确定

[生成程序](../../soc/stream24/column_scales.py)只读取固定的 KWT-1 权重来选择表项。对每列尝试 256 个比例，直接用现有 Rice 编码器计算所需比特数。误差模型假设输入各维不相关且方差为一，量化余数均匀分布。将权重的 F16 码除以 32 得到以 F11 为单位的目标值 $z$，该列 11 位权重码为 $u$，则此列的估算误差为

$$
D_j(s)=\sum_{k=0}^{63}(u_{kj}/s-z_{kj})^2+\frac{1}{3s^2}.
$$

最后一项来自 F10 输出的舍入误差，量化步长相当于两个 F11 单位，均匀量化误差方差为 $2^2/12$。对每层求各列最小误差之和，再除以该层 $\sum z^2$，记为 $d_i$。设 $d_{max}$ 为 12 层中最大的 $d_i$。所选配置把第 $i$ 层的估算误差限制设为 $d_i+(d_{max}-d_i)/4$，让原本误差较低的层有更多机会缩短码流。

对同一层的所有列使用相同的比特代价系数。每列选择使估算误差与比特代价之和最小的比例，程序在 0 至 8 之间二分 25 次寻找满足上述限制的系数。选择四分之一这个比例时参考了两组 12 项测试的误差和用时。600 条验证样本中包含本项目的计时样本。表项生成只用冻结权重，最终 NRMSE 直接用浮点参考和实际定点输出计算。

## 复现

先按[固定尺度仿真](../../soc/stream24/README.md#复现实验)、[Q128 对照](../refs/q128/README.md#复现)和[整机功耗](../../physical/stream24/README.md#复现)准备工程与环境。在仓库根目录执行以下命令，`KWT_PYTHON` 指向 TensorFlow 环境，`PDK` 指向 Nangate45 平台目录。

```bash
set -euo pipefail
src=build/hhaxi/projects/ffn1/reference_sleep/cases/reference_sleep
rtl=build/rtl24
out=build/cols24
vec="$out/vectors"
run="$out/run"
db=build/ppa24/soc
sim=build/ppa24/power/obj/Vstream_tb
python3 -B soc/stream24/column_scales.py prepare "$vec"
cmp "$vec/scales.npy" reference/stream24_scales.npy
python3 -B analysis/refs/q128/operands.py "$src" "$vec/q128" --weight-bits 11 --scales "$vec/scales.npy"
bash analysis/stream24/columns.sh "$rtl" "$vec" "$run"
python3 -B analysis/refs/q128/compare.py "$src" build/q128 "$run/q128.log" --rows 5 --dest "$run/pair"
"$KWT_PYTHON" -B analysis/refs/q128/precision.py "$src" build/commands "$vec/q128" \
  "$run/pair/precision.json" --weight-bits 11 --scales "$vec/scales.npy"
"$KWT_PYTHON" -B soc/stream24/verify_columns.py build/commands "$vec" "$out/validation"
"$KWT_PYTHON" -B analysis/stream24/rounding.py build/commands "$run/rounding"
"$rtl/sim" +FW="$rtl/fw.hex" +VEC="$run/rounding/audio" +MODE=3 +PERIOD=3 \
  +FIRST=0 +LAYERS=12 > "$run/rounding/audio.log" 2>&1
python3 -B analysis/stream24/batch.py "$rtl" "$out/validation" "$out/batch" \
  --rows 5 --jobs 4 --timing-log "$run/audio.log"
for suite in audio q128; do
  dest="$out/columns_$suite"
  bash physical/stream24/measure_window.sh "$db" "$sim" "$rtl/fw.hex" "$vec/$suite" "$dest"
  python3 -B analysis/stream24/window.py "$db" "$sim" "$rtl/fw.hex" "$run/$suite.log" \
    "$dest" "$dest.json"
done
obj=build/ppa24/power/obj
dest="$out/columns_intervals"
bash physical/stream24/interval.sh "$db" "$obj" "$rtl/fw.hex" "$vec/audio" "$dest"
python3 -B analysis/stream24/window.py "$db" "$obj/Vinterval" "$rtl/fw.hex" "$run/audio.log" \
  "$dest" "$dest.json" --intervals
python3 -B analysis/stream24/column_results.py "$rtl" "$vec" "$run" "$out/validation" \
  "$out/batch" "$out" "$out/columns.json"
```

按[逐层读回步骤](../../soc/stream24/README.md#将-sram-中的结果送入下一层)编译 `build/readback` 后，可使用同一份尺度表完成整网推理并单独解码。下例从样本 2 的第 2 层读回 99×256 个数。样本和层号均从 0 开始。

```bash
"$KWT_PYTHON" -B soc/stream24/feedback.py build/readback build/commands "$out/feedback" \
  --scales "$vec/scales.npy"
python3 -B soc/stream24/column_scales.py decode "$vec/scales.npy" 2 \
  "$out/feedback/sample02/layer02/readback.hex" "$out/y.npy"
```
