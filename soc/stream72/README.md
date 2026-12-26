# Stream72 的硬件设计与仿真

[项目首页](../../README.md)　[整机测试台](tb/stream_tb.sv)　[综合与版图](../../physical/stream72/README.md)

如果你想对着波形看一遍这套设计，选 `worst` 的第 0 层就够了。它只有 6,013 个待装载的 32 位字，写回却有 12,672 个字。一开始很容易把这两个数看反。输入和权重用的是压缩码流，结果矩阵里的每一个数都得按原地址存下来。

## 一、从 E203 写出第一条命令开始

[驱动程序](firmware/stream.S)在指令紧耦合存储器（ITCM）里执行。先向 `0xa0080000` 写 1，请求清零。DMA 通过原系统存储译码器向任务区写入 37,128 个零，同时清空内部的 X、W、Y 和两页偏置。E203 读到清零完成标志，才通知发送端可以开始。计时从发送端给出层号、传输方式和间隔开始。

驱动轮询 GPIOB，从 GPIOA 读取任务信息，按层号查表，再把参数和启动命令一起写进控制寄存器。任务期间，CPU 仍然能读这个寄存器。其余外设和系统存储请求要等 DMA 用完接口。[总线桥](rtl/fc1_bridge.sv)在[原有的外设和存储译码器之前](platform/e203_subsys_main.v)选择请求来源，最后只有一个 `sysmem_icb` 端口连到 512 KiB 共享 SRAM。

### 怎样判断一组数据已经可以读了

先传 X 的四路码流，再传 16 组参数。每组由四路权重码流和 16 个偏置组成。发送端跳过各个存储区末尾没用到的空间，写入时仍按原来的地址存放。每包另加一个校验字，所以这项任务从 GPIOA 读入 6,013 + 17 = 6,030 个数据字和校验字。

可以在[装载器](rtl/fc1_loader.sv)里找到 `BARRIER` 状态。校验通过只是进入这个状态的条件。等到待发的字已经送出、所有在途写请求都收到了应答，装载器才把 `x_done` 置 1，或者给已完成的列组数 `panels` 加 1。[计算控制器](rtl/fc1_data.sv)据此决定何时读取 X 和下一组参数。

[读端](rtl/fc1_reader.sv)在发出请求前为解码结果留好位置。四项队列记录返回的数据应该送给哪个解码器。[总线控制器](rtl/fc1_engine.sv)另有一个队列，区分装载写应答和计算一侧的应答。两个队列各管一件事，实际每拍能接收多少个请求仍由原总线握手决定。

## 二、把一个乘加单元展开来看

![四级乘法器的输出进入分段累加器，首项加入偏置，末项合并进位、舍入并饱和到 16 位](../../docs/stream72/dot.svg)

**图 1　一个输出元素的 64 次乘加。** 第一次累加用偏置作初值，此后每拍沿红色虚线取回部分和及进位。最后一个乘积到达时，电路同时保存这一组的末值，后面的两级进位合并可以和下一个点积重叠。[TikZ 源码](../../docs/stream72/dot.tex)

[量化参数](../../v4.3/py/profile42.json)里，输入 X 有 11 位小数，权重 W 有 16 位小数。相乘后是 27 位小数，所以偏置也按 27 位小数存。X 最低一位和 W 最低三位已经清零，[四级乘法器](../p8/rtl/kwt_mul16_pipe.sv)只乘有效的 15 位和 13 位，再把四个零补回乘积低位。

[点积单元](../../v4.3/rtl/kwt43_dot.sv)把 40 位累加器分成低 14 位、中 13 位和高 13 位。平时先记下段间进位，下一拍再加。最后一项算完，把剩下的进位合并，按最接近的数舍入，恰好在中间时取偶数，最后将超出 INT16 范围的结果限制到相应端点。输出保留 11 位小数。

回到[阵列](rtl/fc1_array.sv)。一次选 4 行、16 列，连续 64 拍送入 64 组操作数。99 行要分 25 次，最后一次只写 3 行。256 列又分成 16 组，所以单是向阵列发出读请求，就需要 25 × 16 × 64 = 25,600 拍。这段时间里，控制器可以从另一页写回上一组结果，再预取下一组权重。

## 三、为什么写到第九个字，地址突然跳了

第 0 组只包含第 0 至 15 列。每两个结果拼成一个字，偶数列放低 16 位。写完前八个字，下一笔自然就轮到第 1 行的第 0、1 列了。完整的一行有 256 个数，每个数占 2 字节，所以第九笔的地址是 `0xa0018200`。紧挨着前八个字的 `0xa0018020`，要等到第 1 组才会写。

[写回器](rtl/fc1_writer.sv)用下面的式子计算字节地址。行号 $r$ 取 0 到 98，列组号 $g$ 取 0 到 15，组内的字序号 $p$ 取 0 到 7。

$$
A(r,g,p)=A_Y+512r+32g+4p.
$$

每组写 99 × 8 = 792 个字，16 组正好是 12,672 个。写回器允许前一笔应答还没回来就发出下一笔。计时终点取最后一个写应答，仍在等待应答的时钟周期也算在内。

### 写请求和写应答可以在同一拍完成吗

看[共享 SRAM 控制器](platform/kwt_shared_sram.sv)的 `accept` 和 `pending` 就比较清楚。写命令被接收时，地址和写掩码已经确定，存储器会在这个上升沿写入选中的字节。如果主设备也准备好了，应答就在这个沿被接收，下一拍可以接着写。主设备暂时接不住时，控制器记下应答及错误状态，暂停接收新命令。即便主设备等了好几拍，存储器也只写一次。

读操作要等存储器给出数据，仍然在下一拍返回。这里保留了蜂鸟 E203 原有的存储译码器。它一次只允许一笔请求等待应答，所以写回器可以往前排队，真正到达 SRAM 的仍然是同一个 32 位端口上的逐笔访问。

要单独比较这一点，用同一份固件、同一个发送速度和同一个 `+MODE=3`。第四节的默认配置在写入当拍应答，在构建命令里另加 `--write-ack registered` 并换一个输出目录，就可以观察[下一拍应答](../p8/rtl/kwt_shared_sram.sv)的情况。

### 共享 SRAM 的地址分配

| 用途 | 字节首址 | 布局 |
|---|---|---|
| X | `0xa0001000` | 4 个 1,024 字的槽，有效字数为每槽长度字加 9 |
| W | `0xa0005000` | 16 组，每组 4 个 256 字槽，有效字数为每槽长度字加 2 |
| b | `0xa0016000` | 每组 16 个 32 位数 |
| Y | `0xa0018000` | 12,672 个有效字，后续 3,712 字保持零 |
| 控制 | `0xa0080000` | 共享区外的单字寄存器，须整字写入 |

表里的地址都是共享存储和控制寄存器的字节地址。阵列旁边另有 [32 KiB 局部 SRAM](rtl/fc1_banks.sv)。X 用 8 块 1024 × 16，W 和 Y 各用 32 块 128 × 16。每一块都只有一个端口，在上升沿采样。两页 W 和两页 Y 分别落在不同的存储块里。

<details>
<summary>控制寄存器、GPIO 应答及错误码</summary>

| 写入位段 | 含义 |
|---|---|
| `[1:0]` | 1 请求清零，2 启动任务 |
| `[6]`、`[7]` | 分别选择定速传输、按组取数 |
| `[11:8]` | 层号，0 至 11 |
| `[23:12]` | 从低到高分别是输入、权重和输出的移位参数，各占 4 位 |
| `[31:24]` | 定速传输的字间隔，最少 5 拍 |

读寄存器时，`[0]` 表示忙，`[1]` 表示清零完成，`[15:8]` 返回状态码。0 表示正常。常见错误包括外设访问失败（`0x21`）、长度越界（`0x22`）、校验失败（`0x23`）、命令无效（`0x25`）、系统存储访问失败（`0x26`）和错过传输节拍（`0x28`）。报错后本项输出无效，驱动停机并报告错误。

每包的校验值从 `0x5163d924` 开始。读入一个 32 位数据字，先把累计值循环左移 5 位，再和这个字按位异或。定速模式下，每包首字发出后等 GPIOB[4] 翻转，随后按固定间隔发到校验字。下一包开始前再等一次翻转。因此 17 包共有 17 + 16 = 33 次应答。若发送端无法与系统时钟保持同步，改用逐字应答。

</details>

## 四、自己仿真一次

在 Linux 上准备 Git、Python 3、RISC-V 裸机 GCC、Verilator 5.032、G++、Make 和 Icarus Verilog。下面的命令都从仓库根目录开始，工程路径避开空格。测试台只通过 ITCM 端口装入固件。任务数据从 GPIO 进入。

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
```

先比较首页图 2 的两次仿真。模式 2 等所有包都装完，模式 3 按组取数。两次都用刚编译好的同一份电路和固件。

```bash
for mode in 2 3; do
  build/r4/sim +VEC=v4.3/vec/streams/worst +FW=build/r4/fw.hex +MODE=$mode +PERIOD=5 +FIRST=0 +LAYERS=1
done
```

| 模式 | 首次读请求 `first_read` | 最后一次装载写请求 `load_end` | 末笔写回应答 `cycles` |
|---|---:|---:|---:|
| 2 | 30,392 | 30,383 | 60,281 |
| 3 | 6,241 | 30,393 | 38,826 |

两个模式写回的内容应该完全相同。接着把两套输入各算 12 层，最后故意破坏第一个包的校验字。正常任务会打印 `STREAM_PASS`，损坏的包应得到 `BAD_CHECK_REJECTED`。

```bash
for suite in worst base; do
  build/r4/sim +VEC=v4.3/vec/streams/$suite +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12
done
build/r4/sim +VEC=v4.3/vec/streams/worst +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=1 +BAD_CHECK
python3 -B analysis/stream72/verify.py
```

想换成 32 或 128 个乘加单元，把 `--rows` 改成 2 或 8，并换一个构建目录。最后一条命令会复核两份记录，分别对应[写入当拍应答](../../analysis/stream72/commit.csv)和[下一拍应答及 GPIO72](../../analysis/stream72/cycles.csv)。如果发送节拍会变，另用 `+MODE=1` 测试 GPIO 逐字应答。

<details>
<summary>从整机仿真重新生成首页的五组数据</summary>

保留前面编译好的 `build/r4`，另外编译两种行数。每个日志先记录 `worst`，再记录 `base`。每组包含 24 项任务。

```bash
set -euo pipefail
for rows in 2 8; do
  python3 -B soc/stream72/build.py build/hbird/rtl/e203 "build/r$rows" --rows "$rows"
done
for pair in 2-3 4-3 8-3 4-1 4-2; do
  rows=${pair%-*}
  mode=${pair#*-}
  for suite in worst base; do
    "build/r$rows/sim" +VEC="v4.3/vec/streams/$suite" +FW="build/r$rows/fw.hex" \
      +MODE="$mode" +PERIOD=5 +FIRST=0 +LAYERS=12
  done > "build/$pair.log"
done
python3 -B analysis/stream72/verify.py --commit-logs \
  build/2-3.log build/4-3.log build/8-3.log build/4-1.log build/4-2.log \
  --commit-csv build/rebuilt.csv
cmp analysis/stream72/commit.csv build/rebuilt.csv
```

最后一条命令直接比较两份表。两张表相同时，`cmp` 没有输出，退出码为 0。改了电路后如果周期发生变化，可以按层号先看第一次读、最后一次装载和最后一次写应答分别变了多少拍。

</details>

<details>
<summary>处理器版本和组件测试覆盖了哪些情况</summary>

[共享存储器测试](tb/shared_tb.sv)连续写完 512 KiB 的全部 131,072 个地址，再逐个读回。接下来改变字节掩码、插入越界访问和应答停顿，最后再读一遍整个存储区。共发出 425,984 笔命令，收到同样多的应答。另测了一次写入完成、应答还没被接收时复位的情况，复位后检查已经写入的数据仍然保留。

工程基于 [E203 9f3e34f3](https://github.com/riscv-mcu/e203_hbirdv2/tree/9f3e34f337f5d0a1236a285871ffa2032491617a)，保留原 GPIO、系统存储译码器、访存单元、总线接口和取指单元。时钟、复位和两个 256 KiB 紧耦合存储器沿用 GPIO72 的接法，关闭 NICE 扩展。串口模块给无效发送数据赋默认值，并将未使用的 RBR 字节复位为零。实际读 RBR 仍取接收队列的数据。[串口测试](tb/uart.sh)给上游版本和本版施加相同激励，逐拍比对读数据、中断、串行输出、队列计数和发送使能。

[组件测试](tb/components.sh)检查了 331,694 个有效乘积、1,277 次流水线冲刷、64 个连续点积和 13 项误差公式边界。对装载器，除正常分组和清零外，还分别检查零长度、外设错误、校验字损坏、错过发送节拍、超长输入，并随机改变请求等待时间和应答延迟。

</details>

## 五、从录音重新计算误差

下载 Speech Commands V2 用 Python 3.10 或更新版本。运行指定的 KWT-1 模型和 `best_weights` 时用 Python 3.8.20、TensorFlow CPU 2.4.0、TensorFlow Addons 0.12.1、NumPy 1.19.5、SciPy 1.7.3 和 protobuf 3.20.3。

```bash
python3 -B v2/py/download_speech_commands.py --out build/commands
```

切换到模型环境后执行以下命令。

```bash
python3 -B soc/stream72/accuracy.py --data build/commands --out build/validation600
python3 -B analysis/stream72/precision.py --report build/validation600/accuracy.json \
  --tasks build/validation600/tasks --cases build/validation600/cases.json
build/r4/sim +VEC=build/validation600/tasks +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12
```

选样时使用种子 59185，按[样本记录](../../v4.3/results/accuracy_provenance.json)逐项核对，每类 50 条，静音使用全零波形。脚本先核对 162 个模型张量，再逐条执行浮点推理。每层 FC1 的输入取自这一层注意力之后第一次归一化的输出。

这里要特别留意输出的小数位。写回器直接存下 F11 的 INT16 整数，控制字虽然保留了 `sy`，写回时并没有再移位。因此读到整数 2,048，拿去和浮点模型比较的就是 1.0。脚本还用双精度逐元素复核舍入，40 位整数可以精确表示。

算一层的 NRMSE 时，先把 600 条输入的 15,206,400 个输出元素放在一起，分别求误差和浮点参考的均方根，再用前者除以后者，分母下限为 $10^{-8}$。[结果文件](../../analysis/stream72/accuracy.json)中 `layers` 依次给出层号、该层汇总误差和最大单项误差，后两列都是比值，换成百分数要乘 100。

这一步用软件数值模型算了 7,200 个矩阵。为了在电路上也能检查实际语音输入，脚本取每类的第一条样本，让类别 $i$ 对应第 $i$ 层。12 项任务各有 X、W、偏置和完整输出四个文件，最后一条命令用这 48 个文件做整机仿真。

### 把 600 条输入的 12 层逐项送进 E203

同一层的权重相同，每条录音生成的 X 压缩后却未必一样长，下一组参数到达的时间也会跟着变。只看一条录音，容易把输入的差别算成电路的改进。这里让两种写应答电路各算一遍全部 7,200 项，再用相同的样本号和层号一一配对。

先在模型环境中用一个新目录导出所有样本的 12 层数据。导出后约需 2.2 GB 空间。

```bash
python3 -B soc/stream72/accuracy.py --data build/commands --out build/full600 --export-rtl
```

接下来回到第四节的硬件仿真环境，使用 Python 3.11 或更新版本，配对脚本另需 NumPy 1.23 或更新版本。第四节编译的 `r4` 采用写入当拍应答，这里再编译一份下一拍应答的 `registered`。每个进程模拟一套独立的 E203，`--jobs` 只决定同时运行几个进程。

```bash
python3 -B soc/stream72/build.py build/hbird/rtl/e203 build/registered --rows 4 --write-ack registered
python3 -B analysis/stream72/speech_rtl.py build/registered/sim build/registered/fw.hex \
  build/full600 build/speech_registered --write-ack registered --jobs 5
python3 -B analysis/stream72/speech_rtl.py build/r4/sim build/r4/fw.hex \
  build/full600 build/speech_commit --write-ack commit --jobs 5
python3 -B analysis/stream72/compare_speech.py build/full600 \
  build/speech_registered build/speech_commit build/paired.json --builds build/registered build/r4
```

每项开始前，脚本先核对各文件的校验值。仿真时，测试台检查每一个写地址和写入值，最后再读回完整的结果区。对于前面选出的 12 项语音任务，脚本还会与各自的门级记录逐项比较。每条输入的明细保存在 `tasks.csv`，按层汇总的结果保存在 `speech_rtl.json`。在已完成的仿真命令末尾加上 `--check-only`，可以只核对已有的输入、日志和两份结果文件。

拿第 0 条输入的第 0 层来看。两版都在第 6,241 拍开始读取，都读了 6,013 个字，写回 12,672 个字。收到最后一个写应答时，下一拍应答的版本用了 54,649 拍，写入当拍应答的版本用了 38,826 拍。

把[全部 7,200 对任务](../../analysis/stream72/paired.json)放在一起，两边各读了 48,927,517 个字，写回 91,238,400 个字。总周期从 433,325,396 降到 320,619,081，减少 26.01%。同样的任务数除以两次的总用时，吞吐量从每秒 2,492.35 项提高到 3,368.48 项，提高 35.15%。

<details>
<summary>修改文中的 LaTeX 插图</summary>

四张图共用 [figure.tex](../../docs/stream72/figure.tex) 里的字体、线宽和箭头样式。数据通路、计时和点积单元分别画在 [system.tex](../../docs/stream72/system.tex)、[schedule.tex](../../docs/stream72/schedule.tex) 和 [dot.tex](../../docs/stream72/dot.tex) 里。要改计时图，先在逐层记录里核对第 0 层对应的三列数据，横坐标以千拍为单位。[布局图](../../docs/stream72/floorplan.tex)用微米作坐标单位，左右两图的比例不同。

安装含有 TikZ、standalone 和 mathptmx 的 LaTeX 环境及 dvisvgm 后，在仓库根目录执行以下命令。导出的 SVG 直接供 GitHub 显示，文字和线条可以在对应的 TeX 源文件中分别修改。

```bash
set -euo pipefail
mkdir -p build/figures
cd docs/stream72
for name in system schedule dot floorplan; do
  latex -no-shell-escape -halt-on-error -interaction=nonstopmode -output-directory=../../build/figures "$name.tex"
  dvisvgm --no-fonts --exact --bbox=papersize --output="$name.svg" "../../build/figures/$name.dvi"
done
```

</details>
