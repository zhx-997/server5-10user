# Stream72 的硬件设计与仿真

[整机源码索引](../README.md) · [赛题要求](../../docs/requirements.md) · [整机测试台](tb/stream_tb.sv) · [验证记录与复算](../../analysis/stream72/README.md) · [综合与版图](../../physical/stream72/README.md) · [图纸与源码](../../docs/stream72/README.md)

蜂鸟 E203 通过内存映射寄存器启动 Stream72。固件给出层号和传输参数，DMA 从 GPIO 分组装载输入和权重，计算结果经[写回器](rtl/fc1_writer.sv)按行写入共享 SRAM。[构建脚本](build.py)从本目录选择电路、平台接口和仿真模型，量化参数与原始矩阵见[数值参考](../../reference/README.md)。

Stream72 计算 KWT-1 编码器前馈网络的第一个线性层（FC1）。一次任务使用一层的输入矩阵 $X$、权重矩阵 $W$ 和偏置 $b$，输出 $99\times256$ 个元素。每个输出通道共用一个偏置，计算式为

$$
Y_{i,j}=b_j+\sum_{k=0}^{63}X_{i,k}W_{k,j},
\qquad 0\le i<99,\quad 0\le j<256.
$$

每项任务包含 1,622,016 次有效乘加。输入和权重以压缩码流传输，装载量随数据变化。输出按行完整写回，每两个 INT16 元素组成一个 32 位字。以 `worst` 第 0 层为例，装载量为 6,013 个字，写回量为 12,672 个字。

## 1. 任务启动与数据装载

本页各节的动画取自[同一次第 2 层语音任务](../../docs/stream72/animation/README.md)，编号与[系统总图](../../docs/stream72/animation/media/overview.gif)一致。正文中用于时序对照的 `worst` 第 0 层另有一组固定输入。

![E203 配置任务，DMA 从 GPIO 接收数据，经共享 SRAM 读取并解码，阵列计算后通过原系统总线写回结果](../../docs/stream72/system.svg)

**图 1　FC1 数据通路。** 蜂鸟 E203 通过内存映射寄存器启动加速器。直接存储器访问控制器（DMA）负责装载、取数和写回，三类事务共用原有的 32 位系统总线。连线上的数字表示位宽，红色虚线表示写回路径。[TikZ 源码](../../docs/stream72/system.tex)

[驱动程序](firmware/stream.S)在指令紧耦合存储器（ITCM）中执行。驱动向 `0xa0080000` 写入 1，发起清零请求。DMA 通过系统存储译码器将任务区的 37,128 个字清零，同时清空内部的 X、W、Y 存储区和两页偏置。E203 检测到清零完成标志后通知发送端。计时起点为发送端给出层号、传输方式和字间隔的时刻。

驱动轮询 GPIOB，从 GPIOA 读取任务信息，按层号查表，将定点参数和启动命令一并写入控制寄存器。DMA 占用接口期间，CPU 可读取控制寄存器，其他外设和系统存储请求需等待接口释放。[总线桥](rtl/fc1_bridge.sv)在[原有的外设和存储译码器之前](platform/e203_subsys_main.v)选择请求来源，保留单个 `sysmem_icb` 端口访问 512 KiB 共享 SRAM。

<details>
<summary>动画 ①　从寄存器内容读出层号和定点参数</summary>

![启动字与指令编码，寄存器 a0 给出数据，s2 给出控制地址](../../docs/stream72/animation/media/command.gif)

</details>

<details>
<summary>动画 ②　控制桥如何将外设与存储请求交给 DMA</summary>

![处理器发令与两条通路的切换，控制寄存器仍能响应轮询](../../docs/stream72/animation/media/bridge.gif)

</details>

### 1.1 分组格式与读取条件

第一个包包含 X 的四路码流，随后 16 个参数包各包含四路权重码流和 16 个偏置。发送端省略各存储区尾部的空闲空间，接收端仍按固定首址写入。每包附加一个校验字，因此 `worst` 第 0 层经 GPIOA 接收 6,013 个有效字和 17 个校验字，合计 6,030 个字。

整包校验通过后，[装载器](rtl/fc1_loader.sv)进入 `BARRIER` 状态。待发数据全部送出且所有在途写请求均收到成功应答后，装载器将 `x_done` 置 1，或将已完成的参数组数 `panels` 加 1。[计算控制器](rtl/fc1_data.sv)根据这两个信号决定何时读取 X 和下一组参数。

<details>
<summary>动画 ③　首字握手、包尾校验和分组放行</summary>

![第 2 层的一个输入包和十六个参数包依次接收](../../docs/stream72/animation/media/loader.gif)

</details>

[读端](rtl/fc1_reader.sv)在发出请求前为解码结果预留存储位置，并用深度为 4 的队列记录每笔返回数据对应的解码器。[总线控制器](rtl/fc1_engine.sv)另设应答队列，区分装载写请求与计算侧请求。接口每个周期实际接收的请求数由总线握手决定。

<details>
<summary>动画 ④　共享存储器如何交替接收读请求与装载写请求</summary>

![存储器接口与控制桥两处信号的对照](../../docs/stream72/animation/media/sram.gif)

</details>

<details>
<summary>动画 ⑤　四个解码器如何从不同码长的输入中恢复四行数据</summary>

![各路位游标和写入局部存储器的四个定点数](../../docs/stream72/animation/media/decode.gif)

</details>

### 1.2 双缓冲与分组预取

输入矩阵 X 只装载一次。权重和结果各使用两页局部存储器。以第 1 组计算为例，阵列从一页读取第 1 组权重，DMA 依次写回第 0 组结果、预取第 2 组权重。两次传输共用总线，均可与第 1 组的计算重叠。

在[计算控制器](rtl/fc1_data.sv)中，`PREV_START` 发起上一组结果的写回，`NEXT_START` 发起下一组权重的预取。两项传输完成后，控制器在 `JOIN_TILE` 检查当前组是否算完，再切换存储页。第 0 组省去前一组写回，第 15 组省去下一组预取。最后一组的输出由 `LAST_START` 单独发起写回。

<details>
<summary>动画 ⑥　第 1 组计算期间，第 0 组写回与第 2 组预取的先后关系</summary>

![两页权重和两页结果如何交替使用](../../docs/stream72/animation/media/pages.gif)

</details>

## 2. 定点乘加与阵列组织

![四级乘法器的输出进入分段累加器，首项加入偏置，末项合并进位、舍入并饱和到 16 位](../../docs/stream72/dot.svg)

**图 2　64 项点积的数据通路。** 累加器以偏置为初值，红色虚线表示部分和及进位的反馈路径。最后一个乘积到达后，电路保存当前点积的累加结果，两级进位合并可与下一次点积重叠执行。[TikZ 源码](../../docs/stream72/dot.tex)

按[量化参数](../../reference/py/profile42.json)，输入 X 和权重 W 的小数位数分别为 11 和 16。乘积有 27 位小数，偏置采用相同的小数位数。由于 X 的最低 1 位和 W 的最低 3 位已清零，[四级乘法器](rtl/kwt_mul16_pipe.sv)采用 15 × 13 位有符号乘法，乘积低位补 4 个零以恢复原定点尺度。

[点积单元](rtl/kwt43_dot.sv)将 40 位累加器分为低 14 位、中 13 位和高 13 位。段间进位寄存一个周期后参与累加。最后一项完成后合并剩余进位，按最接近值舍入，等距时取偶数。超出 INT16 范围的结果按上下限饱和，输出保留 11 位小数。

<details>
<summary>动画 ⑦　64 个乘加单元与第一个输出的部分和</summary>

![每个周期广播四个输入和十六个权重，右侧逐项绘出第一个点积](../../docs/stream72/animation/media/array.gif)

</details>

[阵列](rtl/fc1_array.sv)每批处理 4 行、16 列，连续 64 个周期接收操作数。99 行分为 25 批，最后一批仅写回 3 行。256 列分为 16 组，发出全部局部存储器读请求共需 25 × 16 × 64 = 25,600 个周期。计算期间，控制器可访问另一页存储器，依次写回上一组结果并预取下一组权重。

### 2.1 行并行度与乘加单元利用率

参数 `ROWS` 决定每批处理的输入行数 $R$，可取 2、4、8。下表的读请求周期数统计阵列向局部存储器发出操作数地址的周期，每项任务为 $16\times64\times\lceil 99/R\rceil$。整机周期数还包括装载、处理器调度、总线等待和写回，按[两套固定输入的 24 项任务](../../analysis/stream72/commit.csv)取平均。

| 阵列 | 每列组的批数 | 末批有效行数 | 每项读请求周期数 | 平均每项整机周期数 | 乘加单元利用率 |
|:---|---:|---:|---:|---:|---:|
| 2 × 16 | 50 | 1 | 51,200 | 67,787.88 | 74.77% |
| 4 × 16 | 25 | 3 | 25,600 | 44,051.71 | 57.53% |
| 8 × 16 | 13 | 3 | 13,312 | 42,029.83 | 30.15% |

利用率按有效乘加次数与计时区间内可执行的最大乘加次数之比计算。每个乘加单元每周期可接收一对操作数。设 $C_i$ 为第 $i$ 项任务的整机周期数，则

$$
\eta = \frac{24\times99\times256\times64}{16R\sum_{i=1}^{24} C_i}.
$$

由 4 行扩展到 8 行，每项任务发出操作数地址的周期数减少 12,288，整机平均只减少 2,021.88 个周期。分组预取期间，阵列计算和总线传输可以同时进行。即使本组点积已完成，[控制器](rtl/fc1_data.sv)仍须等上一组写回和下一组预取完成，才能切换存储页。

## 3. 共享存储器与总线接口

### 3.1 输出矩阵的地址映射

输出矩阵按行存储，行跨度为 256 × 2 = 512 字节。每两个相邻元素组成一个 32 位字，偶数列占低 16 位。设结果区首址为 $A_Y$，行号 $r$ 为 0 至 98，列组号 $g$ 为 0 至 15，组内字序号 $p$ 为 0 至 7。[写回器](rtl/fc1_writer.sv)按下式计算字节地址。

$$
A(r,g,p)=A_Y+512r+32g+4p.
$$

第 0 组覆盖输出矩阵的第 0 至 15 列。前 8 笔写入第 0 行，第 9 笔转入第 1 行，地址为 `0xa0018200`。地址 `0xa0018020` 对应第 0 行的第 16、17 列，由第 1 组写入。每组写回 99 × 8 = 792 个字，16 组合计 12,672 个字。

<details>
<summary>动画 ⑧　半字拼接、跨行寻址和 16 个列组的写回顺序</summary>

![低半字 40 和高半字 9 组成首个写回字，逐组展开完整矩阵](../../docs/stream72/animation/media/writer.gif)

</details>

### 3.2 写应答与请求顺序

[共享 SRAM 控制器](platform/kwt_shared_sram.sv)以 `accept` 标记命令握手。对于地址有效的写命令，SRAM 在握手的上升沿按字节掩码写入。若主设备同时接收应答，下一周期即可继续写入。否则控制器将 `pending` 置 1，由 `error_q` 保存错误状态，暂停接收新命令，直到应答被接收。等待期间不重复写入。

读操作在下一周期返回数据。写回器允许在前一笔应答返回前发出后续请求，但 E203 的存储译码器在共享 SRAM 接口上只允许一笔未完成请求。所有访问最终通过同一个 32 位端口。任务耗时包含末笔写请求到应答返回的等待时间。

<details>
<summary>动画 ⑨　末笔写回应答与处理器读到空闲状态的时间差</summary>

![第 44,971 周期结束计时，第 44,981 周期处理器读到空闲](../../docs/stream72/animation/media/status.gif)

</details>

第 4 节默认采用同周期写应答。构建[延迟一个周期应答的对照版](platform/registered/kwt_shared_sram.sv)时，增加 `--write-ack registered` 并指定独立输出目录。比较时保持固件、发送间隔和 `+MODE=3` 一致。

### 3.3 地址分配与控制寄存器

| 用途 | 字节首址 | 布局 |
|---|---|---|
| X | `0xa0001000` | 4 个 1,024 字的槽，有效字数为每槽长度字加 9 |
| W | `0xa0005000` | 16 组，每组 4 个 256 字槽，有效字数为每槽长度字加 2 |
| b | `0xa0016000` | 每组 16 个 32 位数 |
| Y | `0xa0018000` | 12,672 个有效字，后续 3,712 字保持零 |
| 控制 | `0xa0080000` | 共享区外的单字寄存器，须整字写入 |

表中地址均为字节地址。阵列另设 [32 KiB 局部 SRAM](rtl/fc1_banks.sv)。X 占用 8 块 1024 × 16 存储器，W 和 Y 各占用 32 块 128 × 16 存储器。各块均为单端口，在上升沿采样。W 和 Y 的两页数据分别存放在独立的存储块中。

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

每包校验值的初值为 `0x5163d924`。每读入一个 32 位数据字，先将累计值循环左移 5 位，再与该字按位异或。定速模式下，发送端发出每包的首字后等待 GPIOB[4] 翻转，随后按固定间隔发送至校验字。相邻两包之间还需等待一次翻转。17 个包合计产生 17 + 16 = 33 次应答。发送端与系统时钟异步时采用逐字应答。

</details>

### 3.4 完成通知后的结果读回

固件通过 GPIOB 发出 `0x400` 完成通知后，[仿真读回模块](../../docs/stream72/animation/readback.sv)直接访问共享 SRAM 的存储数组。该模块通过 `bind` 接入测试台，按地址递增顺序记录 12,672 个字，不占用系统总线。主机用读回的矩阵继续执行 KWT-1。第 3.2 节的 FC1 计时截止于末笔写应答，读回和软件推理单独记录。

<details>
<summary>⑩ 至 ⑫　同一次第 2 层计算如何得到关键词</summary>

**⑩ 读回与激活**　先取低半字，再取高半字。按有符号整数解释，除以 2,048 后逐元素计算 GELU。首字 `0x00090028` 的两个整数依次为 40 和 9。

![按地址还原输出矩阵，并对 99 × 256 个实数计算 GELU](../../docs/stream72/animation/media/activation.gif)

**⑪ 投影与残差**　第二线性层将每行映射回 64 维。主机加上原来的 FC1 输入，按行做层归一化。

![第二线性层点积、残差和逐行归一化](../../docs/stream72/animation/media/projection.gif)

**⑫ 关键词输出**　第 3 至 11 层接着更新第 0 行的分类向量。分类头输出 12 个分数，该样本的最高分对应 `yes`。

![后续编码器更新分类向量，分类头给出 12 个类别的分数](../../docs/stream72/animation/media/recognition.gif)

[从语音重做对照实验](../../docs/stream72/animation/README.md#从语音重做对照实验) · [单次 FC1 与 12 层串联的区别](../../docs/stream72/animation/README.md#同一样本的对照实验)

</details>

## 4. RTL 仿真与组件测试

仿真环境为 Linux，依赖 Git、Python 3、RISC-V 裸机 GCC、Verilator 5.032、G++、Make 和 Icarus Verilog。以下命令在仓库根目录执行，工程路径不含空格。测试台通过 ITCM 端口装入固件，通过 GPIO 传输任务数据。

```bash
set -euo pipefail
mkdir -p build/scratch
export TMPDIR="$PWD/build/scratch"
git clone --filter=blob:none --sparse https://github.com/riscv-mcu/e203_hbirdv2.git build/hbird
git -C build/hbird switch --detach 9f3e34f337f5d0a1236a285871ffa2032491617a
git -C build/hbird sparse-checkout set rtl/e203
python3 -B reference/py/scalar_vectors.py
bash soc/stream72/tb/components.sh build/components build/streams
bash soc/stream72/tb/uart.sh build/hbird/rtl/e203 build/uart
python3 -B soc/stream72/build.py build/hbird/rtl/e203 build/r4 --rows 4
```

### 4.1 单层时序对照

两次仿真使用相同的 4 × 16 阵列、固件和 `worst` 第 0 层输入。共享 SRAM 在写入的同一周期应答，GPIO 包内每 5 个周期传送一个字。模式 2 在全部装载完成后开始取数，模式 3 按组取数。

```bash
for mode in 2 3; do
  build/r4/sim +VEC=build/streams/worst +FW=build/r4/fw.hex +MODE=$mode +PERIOD=5 +FIRST=0 +LAYERS=1
done
```

![全部装载后取数与按组取数的时序对照，后者在装载结束前开始读取输入矩阵](../../docs/stream72/schedule.svg)

**图 3　两种调度方式的执行时序。** 灰条从任务开始延伸至最后一笔装载写请求被接收，白条从首次读请求延伸至末笔写回应答。横坐标以千个时钟周期为单位，下表列出[原始记录](../../analysis/stream72/commit.csv)中的周期数。[TikZ 源码](../../docs/stream72/schedule.tex)

| 模式 | 首次读请求 `first_read` | 最后一次装载写请求 `load_end` | 末笔写回应答 `cycles` |
|---|---:|---:|---:|
| 2 | 30,392 | 30,383 | 60,281 |
| 3 | 6,241 | 30,393 | 38,826 |

模式 3 的首次读请求比最后一笔装载写请求早 24,152 个周期。由于读取后续参数仍需等待装载和总线应答，整项任务实际缩短 60,281 − 38,826 = 21,455 个周期，按 150 MHz 折合 143.03 µs。两种写应答时序下的四组结果见[取数顺序与写应答对照](../../analysis/stream72/README.md#取数顺序与写应答)。

### 4.2 完整任务与错误检测

两种模式应写回相同的结果矩阵。以下命令先对两套固定输入各执行 12 层计算，再向首包注入校验字错误。正常任务的通过标志为 `STREAM_PASS`，错误检测用例的通过标志为 `BAD_CHECK_REJECTED`。

```bash
for suite in worst base; do
  build/r4/sim +VEC=build/streams/$suite +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12 | tee "build/r4/$suite.log"
done
python3 -B analysis/stream72/check_gate.py build/r4/worst.log build/r4/base.log --rows 4 --mode 3
build/r4/sim +VEC=build/streams/worst +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=1 +BAD_CHECK
python3 -B analysis/stream72/verify.py
```

`check_gate.py` 将本次仿真的 24 项逐层记录与[同周期写应答数据](../../analysis/stream72/commit.csv)核对。`verify.py` 同时复核[延迟一个周期应答及 GPIO72](../../analysis/stream72/cycles.csv)的记录。构建 32 路和 128 路阵列时，将 `--rows` 分别设为 2 和 8，并使用独立的构建目录。GPIO 逐字应答对应 `+MODE=1`。

<details>
<summary>复现五种配置的整机周期统计</summary>

以下命令复用 `build/r4`，另行编译两种阵列规模。每份日志按 `worst`、`base` 的顺序记录 24 项任务。

```bash
set -euo pipefail
for rows in 2 8; do
  python3 -B soc/stream72/build.py build/hbird/rtl/e203 "build/r$rows" --rows "$rows"
done
for pair in 2-3 4-3 8-3 4-1 4-2; do
  rows=${pair%-*}
  mode=${pair#*-}
  for suite in worst base; do
    "build/r$rows/sim" +VEC="build/streams/$suite" +FW="build/r$rows/fw.hex" \
      +MODE="$mode" +PERIOD=5 +FIRST=0 +LAYERS=12
  done > "build/$pair.log"
done
python3 -B analysis/stream72/verify.py --commit-logs \
  build/2-3.log build/4-3.log build/8-3.log build/4-1.log build/4-2.log \
  --commit-csv build/rebuilt.csv
cmp analysis/stream72/commit.csv build/rebuilt.csv
```

`cmp` 逐字节比较两份表，完全一致时退出码为 0。若修改电路后总周期数发生变化，可按层号比较首次读取、末笔装载写入和最后一次写回应答的时间，定位差异所在的阶段。

</details>

<details>
<summary>处理器配置与组件测试范围</summary>

[共享存储器测试](tb/shared_tb.sv)覆盖 512 KiB 存储区的全部 131,072 个字地址。测试先连续写入并逐字读回，再改变字节掩码、插入越界访问和应答停顿，最后重新读取整个存储区。共发出 425,984 笔命令，收到相同数量的应答。另在写入完成而应答尚未被接收时施加复位，检查已写入的数据能否保留。

工程基于 [E203 9f3e34f3](https://github.com/riscv-mcu/e203_hbirdv2/tree/9f3e34f337f5d0a1236a285871ffa2032491617a)，保留原 GPIO、系统存储译码器、访存单元、总线接口和取指单元。时钟、复位和两个 256 KiB 紧耦合存储器沿用 GPIO72 的接法，关闭 NICE 扩展。串口模块给无效发送数据赋默认值，并将未使用的 RBR 字节复位为零。实际读 RBR 仍取接收队列的数据。[串口测试](tb/uart.sh)给上游版本和本版施加相同激励，逐拍比对读数据、中断、串行输出、队列计数和发送使能。

[组件测试](tb/components.sh)检查了 331,694 个有效乘积、1,277 次流水线冲刷、64 个连续点积和 13 项误差公式边界。对装载器，除正常分组和清零外，还分别检查零长度、外设错误、校验字损坏、错过发送节拍、超长输入，并随机改变请求等待时间和应答延迟。

</details>

## 5. 语音样本与定点精度验证

下载 Speech Commands V2 需要 Python 3.10 或更新版本。指定的 KWT-1 模型和 `best_weights` 在独立环境中运行，使用 Python 3.8.20、TensorFlow CPU 2.4.0、TensorFlow Addons 0.12.1、NumPy 1.19.5、SciPy 1.7.3 和 protobuf 3.20.3。

```bash
python3 -B reference/py/download_speech_commands.py --out build/commands
```

切换到模型环境后执行以下命令。

```bash
python3 -B soc/stream72/accuracy.py --data build/commands --out build/validation600
python3 -B analysis/stream72/precision.py --report build/validation600/accuracy.json \
  --tasks build/validation600/tasks --cases build/validation600/cases.json
build/r4/sim +VEC=build/validation600/tasks +FW=build/r4/fw.hex +MODE=3 +PERIOD=5 +FIRST=0 +LAYERS=12
```

选样时使用种子 59185，按[样本记录](../../reference/accuracy_provenance.json)逐项核对，每类 50 条，静音使用全零波形。脚本先核对 162 个模型张量，再逐条执行浮点推理。每层 FC1 的输入取自这一层注意力之后第一次归一化的输出。

写回器直接存储 F11 格式的 INT16 整数。控制字保留 `sy` 字段，写回阶段不再移位。与浮点参考比较时，写回值除以 2,048。例如，整数 2,048 对应实数 1.0。脚本以双精度浮点数逐元素复核舍入，40 位整数在该精度下可精确表示。

每层的 NRMSE 按 600 条输入共 15,206,400 个输出元素汇总。分子为定点结果与浮点参考之差的均方根，分母为浮点参考的均方根，下限为 $10^{-8}$。[结果文件](../../analysis/stream72/accuracy.json)中 `layers` 依次记录层号、该层汇总误差和最大单项误差，后两列以比值表示。

软件数值模型共计算 7,200 个矩阵。脚本另选每类的第一条样本，将类别 $i$ 与第 $i$ 层配对，构成 12 项语音测试。每项分别保存 X、W、偏置和完整输出，整机仿真共读取 48 个文件。

### 5.1 两种写应答方式的配对实验

同一层的权重固定，输入矩阵 X 的压缩长度随样本变化，进而影响后续参数的到达时间。为控制这一变量，两种写应答电路各执行全部 7,200 项任务，并按样本号和层号配对。

在模型环境中将所有样本的 12 层数据导出至独立目录，约需 2.2 GB 空间。

```bash
python3 -B soc/stream72/accuracy.py --data build/commands --out build/full600 --export-rtl
```

以下命令在第 4 节的硬件仿真环境中执行，使用 Python 3.11 或更新版本，配对脚本另需 NumPy 1.23 或更新版本。`r4` 采用同周期写应答，`registered` 将写应答延迟一个周期。`--jobs` 指定并行仿真进程数，每个进程独立模拟一套 E203。

```bash
python3 -B soc/stream72/build.py build/hbird/rtl/e203 build/registered --rows 4 --write-ack registered
python3 -B analysis/stream72/speech_rtl.py build/registered/sim build/registered/fw.hex \
  build/full600 build/speech_registered --write-ack registered --jobs 5
python3 -B analysis/stream72/speech_rtl.py build/r4/sim build/r4/fw.hex \
  build/full600 build/speech_commit --write-ack commit --jobs 5
python3 -B analysis/stream72/compare_speech.py build/full600 \
  build/speech_registered build/speech_commit build/paired.json --builds build/registered build/r4
```

脚本在每项任务开始前核对输入文件的校验值。测试台检查每次写入的地址和数据，并在任务结束后读回完整的结果区。12 项语音测试另与各自的门级记录逐项核对。`tasks.csv` 保存逐项明细，`speech_rtl.json` 保存逐层汇总。对已完成的仿真使用 `--check-only`，可直接核对输入、日志和结果文件。

第 0 条输入的第 0 层中，两版电路均在第 6,241 个周期发起首次读取，读取 6,013 个字，写回 12,672 个字。以末笔写回应答为计时终点，延迟一个周期应答的版本耗时 54,649 个周期，同周期应答的版本耗时 38,826 个周期。

[全部 7,200 对任务](../../analysis/stream72/paired.json)中，两版电路各读取 48,927,517 个字，写回 91,238,400 个字。采用同周期写应答后，总周期数从 433,325,396 降至 320,619,081，减少 26.01%。按 150 MHz 换算，吞吐量从 2,492.35 项/秒提高至 3,368.48 项/秒，增幅为 35.15%。

<details>
<summary>修改文中的 LaTeX 插图</summary>

四张图的字体、线宽和箭头样式由 [figure.tex](../../docs/stream72/figure.tex) 统一定义。数据通路、计时和点积单元的源文件分别为 [system.tex](../../docs/stream72/system.tex)、[schedule.tex](../../docs/stream72/schedule.tex) 和 [dot.tex](../../docs/stream72/dot.tex)。计时图以千个时钟周期为横坐标单位，数据取自第 4.1 节的三列时间记录。[布局图](../../docs/stream72/floorplan.tex)以微米为坐标单位，左右两图采用不同的比例尺。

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
