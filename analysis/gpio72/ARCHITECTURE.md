# GPIO72 架构核查与引用记录

[实验数据](README.md) · [构建清单](../../soc/gpio72/build.py) · [赛题指南](../../01_核心参考/赛题介绍.pdf) · [赛题要求汇总](../../docs/requirements.md)

## 设计来源

指南印刷页 2–4 要求使用给定硬件框架，数值精度和计算实现由参赛队自主设计。第 12–13 页列出本科自主创新的 20 分，其中设计方案与创新说明 8 分，同条件对照实验 8 分，答辩与贡献说明 4 分。第 14 页要求提交全部设计来源和引用说明，标明自主设计部分。

| 设计内容 | 来源和本次工作 |
|---|---|
| CPU、总线、外设 | [公开 E203 固定提交](https://github.com/riscv-mcu/e203_hbirdv2/blob/9f3e34f337f5d0a1236a285871ffa2032491617a/rtl/e203/subsys/e203_subsys_main.v)，保留系统译码、GPIO 和存储总线。控制器选择及配置差异见下文 |
| 计算与编码 | 本项目 [v4.3](../../v4.3/py/README.md) 的量化配置、标量模型和四路编码，沿用 [P7](../../soc/p7/rtl/kwt43_core.sv) 的 8 × 16 阵列与双页调度、[P8](../../soc/p8/rtl) 的 ICB 主接口、乘法流水和完整结果写回 |
| 本分支 | [NICE 搬运状态机](../../soc/gpio72/dma.sv)、[E203 驱动](../../soc/gpio72/gpio.S)、[集成变更](../../soc/gpio72/platform.patch)、[GPIO 整机验证](../../soc/gpio72/tb.sv)、对照实验和核查脚本，均为赛后工作 |
| 外部参考 | 以下两个项目用于架构对比和分组放行实验。本分支未移植其 RTL、固件或网表。实际参赛时的团队分工与赛后实验须分开陈述 |

## 沿着数据检查接口

```mermaid
flowchart TD
  G["外部发送器"] <-->|"GPIOA 数据和 GPIOB 控制"| P["E203 原有 GPIO"]
  C["E203 固件"] -->|"NICE 指令"| N["DMA 和 FC1 核"]
  N <-->|"共用一个 32 位 ICB 主口"| L["LSU 和 BIU"]
  L <-->|"外设寄存器"| P
  L <-->|"原有 System Bus"| D["原系统存储译码"]
  D <-->|"32 位 sysmem_icb"| S["512 KiB 共享 SRAM"]
  N <--> R["72 个本地单端口宏"]
```

1. 在[外设译码](https://github.com/riscv-mcu/e203_hbirdv2/blob/9f3e34f337f5d0a1236a285871ffa2032491617a/rtl/e203/subsys/e203_subsys_perips.v)中，GPIOA 在 `0x10012000`，GPIOB 在 `0x10040000`。CPU 处理请求与层号，NICE 搬运逻辑从 `0x10012004` 读数据，通过 `0x10040008` 写应答。GPIOB 只传控制信号，数据口保持 32 位。
2. 加速器选择 NICE 集成。DMA 与计算核分时使用同一个 [ICB 主接口](../../soc/p8/rtl/kwt43_icb_master.sv)，向 [LSU](https://github.com/riscv-mcu/e203_hbirdv2/blob/9f3e34f337f5d0a1236a285871ffa2032491617a/rtl/e203/core/e203_lsu_ctrl.v) 发请求。系统访存经过 [E203 主子系统](https://github.com/riscv-mcu/e203_hbirdv2/blob/9f3e34f337f5d0a1236a285871ffa2032491617a/rtl/e203/subsys/e203_subsys_main.v) 和 [存储译码 O4](https://github.com/riscv-mcu/e203_hbirdv2/blob/9f3e34f337f5d0a1236a285871ffa2032491617a/rtl/e203/subsys/e203_subsys_mems.v)。顶层将 `sysmem_icb_*` 接到[共享 SRAM 的单一接口](../../soc/p8/rtl/kwt_shared_sram.sv)，地址范围 `0xa0000000–0xa007ffff`。测试平台只在启动时经 ITCM 端口装载固件，任务 X、W、b 均经过 GPIO。
3. 每项先清空任务区和 72 个内部宏。数据尾字收到写回应答且帧尾校验成功后，E203 填写描述符并发起 FC1。计算核从共享 SRAM 读回操作数，写回完整 Y。测试台的层次化读回服务于事后校验，发送端观察 GPIO 和时钟。
4. 赛题答疑 1、2、5、9、11–18 允许 DMA、打包及规定接口能力内的调度。这里保持 32 位原接口，未引入共享 SRAM 专用装载口、独立写回口、宽总线或预存任务权重。定速模式保留 ICB 的 ready/valid，外部 GPIO 发送器另有固定节拍假设。正式平台节拍可变时优先使用逐字应答。

## 参考架构与取舍

### XR097 / KWT-Stream-Engine

核查版本 [a77db036](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/README.md)，仓库采用 [Apache-2.0](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/LICENSE)。[SoC 说明](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/docs/spec/kse_soc.md)及[仲裁器](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/rtl/kse_soc/kse_sys_bus.sv)列出 CPU、[参数装载器](https://github.com/XR097/KWT-Stream-Engine/blob/a77db036aa4394c43329c1686f6f2373adab7165/tb/kse_soc/kse_param_loader.sv)和 NPU DMA 三个主设备，共用 32 位端口。装载器收齐一批成功响应后更新 WPTR，DMA 读取受已完成的进度限制。它测量十二层编码器任务，工作量有别于本科单次 FC1。

可借鉴的是分开记录已送出和已收到成功写响应的数量，按已完成范围放行预取。对于本项目带填充空洞的地址布局，应按分组记录有效地址，单一连续指针跨过空洞会丢失语义。

### gugugugg / kwt-e203-ffn

核查版本 [3980a38a](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/README.md)，仓库采用 [MIT](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/LICENSE)。选用 MGPR 的[系统接线](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/complete_soc/ffn_ag_mgpr/e203_subsys_main.v)、[主设备仲裁与提交计数](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/complete_soc/ffn_ag_mgpr/kwt_sysbus_masters.sv)、[计算核](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/build/optimization/rtl_sources/ffn_ag_mgpr/encoder/kwt_threebank_core.sv)及[装载格式](https://github.com/gugugugg/kwt-e203-ffn/blob/3980a38a1234db54f3e9405fe5410693a52cde05/numeric/格式说明.md)。输入、参数分别记录物理写入进度，按 16 列组织参数，交错发送首批输入和参数。该版本使用 64 路 MAC，主机通过台架的 `host_cmd_*` 送入仲裁器。

可借鉴的是把一组计算需要的偏置、移位信息和权重尽早放在一起。参考仓库的三主接线涉及答疑 16 对原总线接入位置的要求。这里保留已有 GPIO 入口，未对外部项目作赛方合规判定。

## 分组装载顺序实验

[脚本](release.py)把两个思想结合起来，保留原量化移位、所有地址和数据，依次安排 X 和 16 组「本组权重、对应的 16 个偏置」。每个字在成功写应答后才计入就绪范围。对照原顺序 X、全部 W、全部 b。复现时先生成冻结向量，再运行 `python3 -B analysis/gpio72/release.py`。

| 固定向量 | 分组数 | 总载荷字 | 12 项首组到齐所需字数之和，原顺序 | 分组顺序 |
|---|---:|---:|---:|---:|
| worst | 192 | 76,085 | 73,205 | 22,340 |
| base | 192 | 85,433 | 82,553 | 31,688 |

[实验记录](https://github.com/zhx-997/server5-10user/actions/runs/51777437865)核对了每个有用字的地址与数值，以及每个分组所需的 X、W、b。按 24 项计算，首组操作数齐备所需平均字数从 6,489.92 降至 2,251.17，减少 65.31%。传输总量仍为 161,518 字。

当前 RTL 在整帧校验后执行计算。要实际提前启动，还需要给每组独立的校验与错误恢复，安排单个 NICE 主口在 GPIO 读、SRAM 写入、取数和输出间切换，并让发送端配合停顿。当前每 13 拍送一个字的固定节奏与任意插入的取数操作冲突。分组就绪结果仅用于评估数据依赖，未计入吞吐。

## E203 集成差异

[构建脚本](../../soc/gpio72/build.py)的 `--upstream` 模式逐个检查 9 个 RTL 文件的来源。与 P7 集成相比，移除了自定义取指、LSU 请求寄存级、ITCM 和通用 SRAM 控制器的替换，保留原系统总线和外设。上游 [子系统顶层](https://github.com/riscv-mcu/e203_hbirdv2/blob/9f3e34f337f5d0a1236a285871ffa2032491617a/rtl/e203/subsys/e203_subsys_top.v)与[本项目副本](../../soc/p7/rtl/e203_subsys_top.v)的功能差异是将系统时钟、核心复位导出给同域 SRAM。两种构建都沿用 P8 的 ITCM、DTCM 各 18 位字节地址配置，使用项目 NICE 适配器和共享存储包装。这两处配置及最外层接线需在赛方冻结工程中核对。指南框图标注了 GPIOA/B、ITCM 和 DTCM，未标注 TCM 容量。

[实测对照](upstream.log)使用同一套参考文件逐项核对传输量、读写次数和 Y 值。P7 的四模式对照见 [results.log](results.log)。上游模式的定速和逐字应答各运行两个 12 项套件，每种模式均核对 304,128 个结果字。公开 E203 的仿真时钟与赛方指定工艺的 150 MHz 时序验收分别记录。
