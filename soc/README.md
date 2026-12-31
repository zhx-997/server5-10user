# 蜂鸟 E203 与 FC1 加速器源码索引

[Stream24](stream24/README.md) 采用 24 块局部 SRAM 和分段预取。两版共用固件和系统总线接口，通过构建选项选择计算与传输逻辑。以下索引对应默认的 Stream72。

[仓库首页](../README.md) · [整机设计说明](stream72/README.md) · [输入与定点参考](../reference/README.md) · [仿真记录](../analysis/stream72/README.md)

[build.py](stream72/build.py) 是整机编译入口。`firmware()` 生成 E203 启动映像并核对逐层量化参数，`rtl()` 列出计算与传输电路，`platform()` 将本目录的平台文件与指定版本的 E203 组合。综合使用相同的源文件选择函数，存储器和时钟模型由[综合入口](../physical/stream72/map.py)选取。

## 一次任务经过的模块

| 阶段 | 文件 | 可核对的接口或行为 |
|:---|:---|:---|
| 固件启动 | [stream.S](stream72/firmware/stream.S) · [link.ld](stream72/firmware/link.ld) | 从指令存储器启动，发出清零与计算命令，轮询状态码 |
| 总线接入 | [整机顶层](stream72/platform/kwt_e203_soc_top.v) · [子系统](stream72/platform/e203_subsys_main.v) · [总线桥](stream72/rtl/fc1_bridge.sv) | 处理器和 DMA 在原有系统总线上访问共享 SRAM |
| 数据装载 | [装载器](stream72/rtl/fc1_loader.sv) · [读取器](stream72/rtl/fc1_reader.sv) · [解码器](stream72/rtl/kwt43_unpack.sv) | 核对 GPIO 包校验字，按已完成的分组取数，解出输入和权重 |
| 乘加与量化 | [阵列](stream72/rtl/fc1_array.sv) · [乘法器](stream72/rtl/kwt_mul16_pipe.sv) · [点积](stream72/rtl/kwt43_dot.sv) · [量化](stream72/rtl/kwt_quantize.sv) | 默认 4 行、16 列，每个点积累加 64 项乘积与一份偏置 |
| 写回与检查 | [写回器](stream72/rtl/fc1_writer.sv) · [整机测试台](stream72/tb/stream_tb.sv) | 按行写回 12,672 个字，比较地址、数据和最终读回结果 |

## 同名模块的选用条件

同一份设计中只编译一份 `kwt_shared_sram.sv`。默认的 [commit](stream72/platform/kwt_shared_sram.sv) 在写入当周期返回应答，指定 `--write-ack registered` 时选取[下一周期应答的版本](stream72/platform/registered/kwt_shared_sram.sv)。两者的[配对实验](stream72/README.md#51-两种写应答方式的配对实验)保持输入、固件和阵列配置一致。

`kwt_banked_sram.sv` 有两种实现。[仿真版本](stream72/tb/kwt_banked_sram.sv)提供可读写的存储器模型，[赛用综合版本](../physical/stream72/kwt_banked_sram.sv)实例化存储器宏。公开工艺的映射和面积换算见[物理设计目录](../physical/README.md)。

从[硬件说明第 4 节](stream72/README.md#4-rtl-仿真与组件测试)可依次完成组件、串口和整机测试。历史 P7、P8 系列和 GPIO72 的源码位置见[归档目录](../docs/README.md#历史版本)。
