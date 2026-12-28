# 蜂鸟 E203 整机工程

[仓库首页](../README.md) · [技术文档版本表](../docs/README.md) · [各版验证记录](../analysis/README.md)

本目录按接入 E203 的方式分版。每套工程都调用第一线性层计算核，但装载源、启动方式和写回电路有所不同。赛时固件逐字装载的方案另见 [CONTEST.md](../CONTEST.md)。

| 目录 | 数据进入共享 SRAM 的方式 | 启动与输出 | 构建或验证入口 |
|:---|:---|:---|:---|
| [p7/](p7/README.md) | 装载器用邮箱字发布已写入的权重组数 | NICE，压缩写回 | [组件与矩阵测试](p7/flow/run_local_units.py) · [整机日志](../VERIFICATION.md#5-e203-固件驱动的系统仿真) |
| [p8/](p8/README.md) | 在原系统译码器上游仲裁装载与计算请求 | NICE，逐行完整写回 | [P8.3 构建](p8/run.py) · [P8 至 P8.3 对照](../analysis/fc1/README.md) |
| [gpio72/](gpio72/README.md) | DMA 从 GPIO 接收数据，经原系统总线写入 | NICE，完整写回 | [构建脚本](gpio72/build.py) · [控制器对照](../analysis/gpio72/README.md) |
| [stream72/](stream72/README.md) | DMA 通过 GPIO 收包，校验完成并收到写应答后按组取数 | 内存映射寄存器，完整写回 | [构建脚本](stream72/build.py) · [逐项验证](../analysis/stream72/README.md) |

## 源码复用关系

[v4.3 的文件清单](../v4.3/rtl.f)描述独立核。P7、P8 和 GPIO72 在集成时分别选择计算模块、总线主接口和写回器。P8 的 [run.py](p8/run.py) 会在单独的构建目录应用 [integration.patch](p8/integration.patch)，替换独立核的写回器、乘法器和总线主接口。

Stream72 使用自己的 [fc1_bridge](stream72/rtl/fc1_bridge.sv) 和 [fc1_data](stream72/rtl/fc1_data.sv)。其中 [点积单元](../v4.3/rtl/kwt43_dot.sv)来自 v4.3，[乘法器](p8/rtl/kwt_mul16_pipe.sv)来自 P8，[子系统顶层](p7/rtl/e203_subsys_top.v)来自 P7。共享存储控制器可在[同周期应答](stream72/platform/kwt_shared_sram.sv)和[下一周期应答](p8/rtl/kwt_shared_sram.sv)之间选择。两份文件定义同名模块，由构建脚本按参数选用。

## 对照一项任务

P7 的有效结果字数随码流长度变化。P8、GPIO72 和 Stream72 都写回 99 × 256 个 INT16 元素，每层固定写回 12,672 个 32 位字。比较总线流量时，应分别核对输入和参数装载、加速器读请求及结果写回。各项的计时起点见[验证目录](../analysis/README.md)。
