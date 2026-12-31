# Stream24 的存储与计算

Stream24 在蜂鸟 E203 上执行 KWT-1 前馈网络的第一个线性层。每项接收一张 99×64 的输入矩阵、一张 64×256 的权重矩阵和 256 个偏置，写回 99×256 个有符号数。处理器运行驱动，计算阵列执行全部 1,622,016 次有效乘加。

[性能与精度](../../analysis/stream24/README.md) · [Q128 对照](../../analysis/refs/q128/README.md) · [综合与物理实现](../../physical/stream24/README.md) · [Stream72](../stream72/README.md)

## 计算阵列

主配置有 5 行、16 列，共 80 个有符号乘法器。每列连续两个周期使用同一个权重，第一周期处理一组 5 行，第二周期处理下一组 5 行。两组部分和分别保存。最后一批只有 9 行，最后一个乘法位置补零，写回端只接收 9 行。

| 存储 | 原 Stream72 | Stream24 | 访问时序 |
|---|---:|---:|---|
| 输入 X | 8 × 1024×16 | 8 × 1024×16 | 每行按行号除以 8 的余数分配存储体。5 行跨越第 7 号存储体时，剩下的行从第 0 号继续读取 |
| 权重 W | 32 × 128×16 | 16 × 128×16 | 每个单端口宏的低 64 行和高 64 行各存一页。读出一行后，下一周期用保持寄存器供数，端口可写入另一页 |
| 局部结果 Y | 32 × 128×16 | 两组结果寄存器 | 每组保存 5×16 个结果，按行取出。写回尚未接受上一批末字时，当前批在最后一个乘积前停住 |

[输入存储体选择](rtl/stream24_x5.sv) · [权重页和应答顺序](rtl/stream24_data.sv) · [乘加器及两组部分和](rtl/stream24_array.sv) · [写回器](rtl/stream24_writer.sv)

## 输入和输出格式

加载器与四路解码器沿用 [Stream72 的 Rice 码流](../stream72/README.md)。主配置保留原输入量化参数，将每层权重的移位数统一为 5。输入按 11 位小数编码，权重先按 16 位小数编码，再舍入到 32 的整数倍。偏置按 27 位小数编码。输入和权重恢复移位后至少分别有 1 位、5 位恒为零，乘法器只需 15×11 位。

每条乘加通路把偏置的低四位留到末端，其余位和乘积用 34 位有符号数累加。计算结束后补回偏置低位，直接从 27 位小数舍入到 10 位小数，恰好在中点时取偶数。结果超出 −8192 至 8191 的整数范围时饱和。

每个输出位置占用固定的 14 位，按行排列，每 16 个位置连续写 7 个 32 位字，低位先写。结果区首址为 `0xA0018000`，每行 448 字节，每项共 11,088 字。解码后的整数除以 1,024 得到实数。数值模型、打包和独立读回算法见 [vectors.py](vectors.py)。

## 传输、应答与清零

E203 从 ITCM 运行[驱动](../stream72/firmware/stream.S)，将启动字写入 `0xA0080000`。DMA 经原外设通路读 GPIOA，经原 32 位系统总线和单个 `sysmem_icb` 端口写入、读回和更新 512 KiB 共享 SRAM。装载器、操作数读端和结果写回端共用该通路。控制桥在任务结束前保留总线所有权，CPU 可读本地状态。

1. 输入的四路码流各取至多 64 个字组成一包，按路号依次发送，已耗尽的路跳过。每包附带一个校验字。首字通过 GPIOB 握手，主配置在包内每 3 周期取一个字。
2. 装载器只有在校验通过、待发送寄存器为空、该包写应答全部成功后才放行。读端按四路各自的字地址检查放行范围。参数分成 16 包，每包包括 16 列权重及其偏置。
3. 处理器执行 WFI 等待中断。控制桥保留完成电平，直至处理器在空闲状态读取结果。GPIOB 输出 `0x400` 后主机可接收整张矩阵。性能计时在共享 SRAM 最后一次结果写应答结束，固件通知另计。
4. 首次启动、上一项失败或 CPU 在空闲时写过系统存储器，均执行 37,128 字全区清零。其他任务用上一项实际写入的 X 与 W 最大偏移，逐路清零所有可能写过的地址，再清偏置、完整输出和描述符区。未写入的空闲区保持上次清零后的值。局部 SRAM 使用独立计数器清空全部地址。手动写命令 `5` 可要求全区清零。

输入校验错误返回状态 `0x23`，非法命令返回 `0x25`，码流过短返回 `0x31`。发生错误时 GPIOB 的最高位置位，状态码在第 19 至 12 位。后续权重包出错时，先前列组可能已写回，整项数据均应丢弃。主机确认错误后，固件回到清零流程。

[GPIO 装载器](../stream72/rtl/fc1_loader.sv) · [读端](../stream72/rtl/fc1_reader.sv) · [总线调度](../stream72/rtl/fc1_engine.sv) · [中断与寄存器](../stream72/rtl/fc1_bridge.sv)

## 复现实验

命令在仓库根目录执行，工程路径不要含空格。使用和 [Stream72](../stream72/README.md) 相同的蜂鸟 E203 提交、KWT-1 权重和验证集。编译使用 Verilator 5.048、Icarus Verilog 12.0、RISC-V GCC 14.2、G++ 和 Make。数值模型使用 Python 3.8.20、TensorFlow CPU 2.4.0、TensorFlow Addons 0.12.1 和 NumPy 1.19.5。其余脚本使用 Python 3.11 或更新版本和 NumPy。

用仓库中的 [12 张 F11 输入矩阵](../../reference/stream24_inputs.npz) 和冻结权重即可重复 36 项整机实验。输入文件只保存形状为 12×99×64 的有符号整数数组。生成程序重新计算每一项的输出并与原始记录的校验值逐份核对。已准备的 E203 可按相同目录复用。每次生成新的验证集或实验结果时选用空目录。

```bash
set -euo pipefail
export TMPDIR="$PWD/build/scratch"
mkdir -p "$TMPDIR"
git clone https://github.com/riscv-mcu/e203_hbirdv2.git build/hbird
git -C build/hbird switch --detach 9f3e34f337f5d0a1236a285871ffa2032491617a
python3 -B soc/stream24/replay.py build/w11 --weight-bits 11 \
  --accuracy analysis/stream24/results/accuracy.json
bash soc/stream24/components.sh build/lanes
bash soc/stream24/run.sh build/hbird/rtl/e203 build/rtl24 build/w11 build/w11/audio
```

要从 600 条验证输入重新计算逐层误差，将 `KWT_PYTHON` 设为上述 TensorFlow 环境中的解释器，再执行以下命令。第一条命令从 Google 取得 Speech Commands V2 并校验原压缩包。

```bash
python3 -B reference/py/download_speech_commands.py --out build/commands
"$KWT_PYTHON" -B soc/stream24/qualify.py --data build/commands \
  --out build/full11 --weight-bits 11 --export-rtl
python3 -B analysis/stream24/batch.py build/rtl24 build/full11 build/speech24 --rows 5 --jobs 4
```

整机测试逐字检查地址、数据、应答和实际 SRAM 数组，并检查上项所有已写位置都收到清零。一次启动最多连续测试 16 条语音，每条使用 12 层参数各一次。完整仿真结束后，给最后一条命令添加 `--check-only` 可复核全部原始日志。

[六项异常和连续重试测试](../stream72/tb/stream_tb.sv)覆盖首包及后续包校验错误、X 码流过短、预取权重码流过短、后续权重包校验错误和非法层号。驱动在每次错误后接受主机确认并重新清零，最后执行一次正常任务。

## 将 SRAM 中的结果送入下一层

[读回测试台](tb/stream24_readback.sv)等到 E203 通过 GPIOB 报告完成，从共享 SRAM 逐字导出当前层的 11,088 个字。[推理程序](feedback.py)先与定点参考核对，再将导出的 14 位结果按 F10 还原，送入主机上的激活函数、FC2 和后续网络。下一层的输入包含此前各层的定点误差。

在准备完验证集和 TensorFlow 环境后执行以下命令。选用样本号 0 至 11，每类一条。每个样本调用 12 次 E203 整机仿真，每次重新启动并读取一层。此实验用于验证逐层数据传递，连续吞吐另由上面的批量仿真计量。

[固定尺度的读回记录](../../analysis/stream24/results/feedback.json)共 144 项。逐字核对 1,596,672 个 32 位字，解码 3,649,536 个输出位置。12 条输入的分类分数向量均与逐层使用定点软件模型的结果一致，类别都与标签相符。样本 2 识别为 `yes`，Softmax 分数 90.8011%。600 条验证输入的分类结果单独记录在[性能与精度报告](../../analysis/stream24/README.md)。

```bash
python3 -B soc/stream72/build.py build/hbird/rtl/e203 build/readback \
  --stream24 14 --rows 5 --weight-bits 11 --readback
"$KWT_PYTHON" -B soc/stream24/feedback.py build/readback build/commands build/feedback
```
