# Stream72 · E203 System Bus 版 FC1

E203 执行[裸机驱动](firmware/stream.S)，根据层号选择冻结的量化参数，启动清零和计算两条命令。加速器用原 GPIO 和 32 位系统总线完成装载、取数和写回。每层输出 99 × 256 个 INT16，按行排列，每字低半部为偶数列。一次任务执行 1,622,016 次有效乘加。

## 数据从哪里来

1. 处理器从 ITCM 执行，向 `0xa0080000` 写入清零命令。DMA 经过原存储译码器写零 37,128 字，并清空内部 X、W、Y 及两页偏置。处理器检查完成标志后通知发送端。
2. 从发送端给出层号、模式和节拍开始计时。处理器轮询 GPIOB，读取 GPIOA 的任务信息，写控制寄存器。DMA 通过原 PPI 外设译码器读 GPIOA、写 GPIOB，应答与数据共用原外设接口。
3. [装载器](rtl/fc1_loader.sv)先接收四路 X，再按列组接收四路 W 和本组 16 个偏置。每组末尾另送一个校验字。每个字保存到原位置，省去的只有未使用的槽尾地址。校验正确且该组的写应答全部返回，才向读端公布进度。
4. [读端](rtl/fc1_reader.sv)在发出请求时预留解码槽位，用 4 项队列把按序应答送回相应的解码器。[写回器](rtl/fc1_writer.sv)允许多笔待应答写入，最后一笔成功应答后才报告完成。平台的原始缓冲深度、握手及每拍可接收请求数仍由上游模块决定。
5. [计算控制器](rtl/fc1_data.sv)在当前组乘加期间先回写上一组，再取下一组权重。两页 W 和两页 Y 独立访问。[阵列](rtl/fc1_array.sv)一次广播 16 个权重，按 2、4 或 8 行选择 X，只读有效行。最后一个不满组按 99 行截断。

[接入点](platform/e203_subsys_main.v)在原外设和存储译码器上游。CPU 通过 MMIO 发命令和轮询，任务期间其他 CPU 外设及系统访存请求等待 DMA 释放。单一 `sysmem_icb` 连接 512 KiB 共享 SRAM。接线沿用 GPIO72 的时钟和复位导出、两个 256 KiB TCM，关闭 NICE 扩展。平台副本按 [E203 9f3e34f3](https://github.com/riscv-mcu/e203_hbirdv2/tree/9f3e34f337f5d0a1236a285871ffa2032491617a) 构建。串口副本保留原始许可，给无效发送数据赋默认值、把未使用的 RBR 寄存器字节复位到零。实际读 RBR 取 RX FIFO。原 GPIO、系统存储译码器、LSU、BIU、IFU 均来自同一上游提交。

## 数值与存储

使用 [profile42](../../v4.3/py/profile42.json) 和本仓库的四路码流。X 为 F11、W 为 F16、偏置为 F27，F 后数字表示小数位数。乘法流水保留有效位，40 位累加每个输出只加一次偏置。末端按最近偶数舍入到 F11，再饱和至 INT16。[局部 SRAM](rtl/fc1_banks.sv)包括 8 颗 1024×16 的 X、32 颗 128×16 的 W、32 颗 128×16 的 Y，共 32 KiB，均为单端口。所有宏在上升沿采样。

| 用途 | 字节首址 | 布局 |
|---|---|---|
| X | `0xa0001000` | 4 个 1,024 字的槽，有效字数为每槽长度字加 9 |
| W | `0xa0005000` | 16 组，每组 4 个 256 字槽，有效字数为每槽长度字加 2 |
| b | `0xa0016000` | 每组 16 个 32 位数 |
| Y | `0xa0018000` | 12,672 个有效字，后续 3,712 字保持零 |
| 控制 | `0xa0080000` | 共享区外的单字寄存器，须整字写入 |

控制字 `[1:0]` 为 1 时清零，为 2 时启动。`[6]` 选择定速传输，`[7]` 启用分组计算。`[11:8]` 为层号，`[23:12]` 从低到高依次为三个 4 位量化移位数，`[31:24]` 为定速间隔。读取返回忙位 `[0]`、清零完成位 `[1]` 和状态码 `[15:8]`。状态码 0 表示正常。错误码 0x21、0x22、0x23、0x25、0x26、0x28 分别指外设、长度、校验、命令、系统存储和发送节拍错误。报错后整个任务的输出无效，驱动停机报告错误。

首包为 X，后接 16 个 W 与 b 的组合包。校验初值为 `0x5163d924`，每个 32 位载荷字先把累计值左循环移位 5 位，再按位异或该字。每包独立校验。模式 1 每字等待 GPIOB[4] 翻转。模式 3 在每包首字后等待翻转，随后按固定周期发送直到校验字，下一包开始前再等待翻转。模式 2 使用相同的定速发送，全部装载后才启动计算。定速测量要求源与系统时钟同步，服务时间可变时用逐字应答模式。

## 从空构建目录开始

在仓库根目录，用 Python 3、Git、RISC-V 裸机 GCC、Verilator 5.032、G++、Make 和 Icarus 运行。路径应避免空格。测试台经 ITCM 端口装载的只有固件，发送端只驱动 GPIO 和复位、时钟。

```bash
set -euo pipefail
mkdir -p build/scratch
export TMPDIR="$PWD/build/scratch"
git clone --filter=blob:none --sparse https://github.com/riscv-mcu/e203_hbirdv2.git build/hbird
git -C build/hbird switch --detach 9f3e34f337f5d0a1236a285871ffa2032491617a
git -C build/hbird sparse-checkout set rtl/e203
python3 -B v4.3/py/scalar_vectors.py
bash soc/stream72/tb/components.sh build/components v4.3/vec/streams
bash soc/stream72/tb/uart.sh build/hbird/rtl/e203 build/uart
python3 -B soc/stream72/build.py build/hbird/rtl/e203 build/r4 --rows 4
for suite in worst base; do
  build/r4/sim +VEC=v4.3/vec/streams/$suite +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12
done
build/r4/sim +VEC=v4.3/vec/streams/worst +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=1 +BAD_CHECK
python3 -B analysis/stream72/verify.py
```

更改 `--rows` 为 2 或 8 时采用独立构建目录。各层计时、读写量与断言可查[逐层记录](../../analysis/stream72/cycles.csv)和[整机测试台](tb/stream_tb.sv)。交叉核查采用 [MGPR 和 KSE 的原始 RTL](../../analysis/refs/README.md)。

[组件测试](tb/components.sh)检查 331,694 个有效乘积、1,277 次流水线冲刷、64 个连续点积和 13 项误差公式边界。每套输入还检查清零、正常分组、零长度、外设错误、校验字损坏、错过发送拍和超长输入，包含随机命令阻塞及应答延迟。UART 测试对未改动的上游版本和本版分别执行相同激励，逐拍比较读数据、中断、串行输出、FIFO 计数以及发送使能。

## 语音精度复现

采用 ARM 指定模型及 `best_weights`。下载使用 Python 3.10 或更新版本，模型运行环境使用 Python 3.8.20、TensorFlow CPU 2.4.0、TensorFlow Addons 0.12.1、NumPy 1.19.5、SciPy 1.7.3 和 protobuf 3.20.3。两条命令分别在相应环境中执行。

```bash
python3 -B v2/py/download_speech_commands.py --out build/commands
python3 -B soc/stream72/accuracy.py --data build/commands --out build/validation600
python3 -B analysis/stream72/precision.py --report build/validation600/accuracy.json \
  --tasks build/validation600/tasks --cases build/validation600/cases.json
build/r4/sim +VEC=build/validation600/tasks +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12
```

样本取自 Speech Commands V2 验证划分，按 [原名单](../../v4.3/results/accuracy_provenance.json)核对。种子 59185，每类 50 条，静音为全零波形。脚本比较 162 个检查点张量，逐样本执行原始推理。对每层、每条语音从注意力后的第一次归一化输出取输入，定点编码后计算 FC1，再将结果还原为浮点数。每层分别累加误差平方和和浮点参考平方和，除以该层全部 15,206,400 个元素后开方。误差 RMS 除以参考 RMS，分母下限为 1e-8。

数值模型直接使用最近偶数舍入、饱和后的 INT16 输出，除以 2048 恢复物理数值。参数表中的 `sy` 字段保留在控制字内，完整写回器不执行额外输出移位。逐元素另用双精度最近偶数舍入核对结果，40 位累加整数可以精确表示。

[实测结果](../../analysis/stream72/accuracy.json)的 `layers` 依次记录层号、汇总误差与最大单项误差，均为比值。层号从 0 开始，第 4 层的汇总误差最高。精度验证执行软件数值模型。脚本还按固定规则选每类第一条语音，类别 i 对应第 i 层，导出 12 项硬件任务以及输入、权重、偏置和完整输出的摘要。48 个文件由测试台和独立复核脚本共同使用。
