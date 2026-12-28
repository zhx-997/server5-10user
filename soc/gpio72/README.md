# GPIO72 整机源码

[整机版本表](../README.md) · [架构与接口](../../analysis/gpio72/ARCHITECTURE.md) · [实验与复核命令](../../analysis/gpio72/README.md)

GPIO72 保留 P8 系列的完整矩阵写回和 72 块局部存储器，由 E203 通过 NICE 调度 DMA 从 GPIO 取数。与 [P8.3](../p8/README.md) 相比，装载器使用原外设接口。与 [Stream72](../stream72/README.md) 相比，本版在装载结束后启动计算。

| 文件 | 所在环节 | 对照资料 |
|:---|:---|:---|
| [gpio.S](gpio.S) | E203 固件，发出装载与计算命令 | [赛时固件逐字搬运](../../CONTEST.md) |
| [dma.sv](dma.sv) | 读取外设、处理握手与帧校验、写共享 SRAM | [请求阻塞测试](../../analysis/gpio72/stalls.sv) |
| [platform.patch](platform.patch) | 将 DMA 接到原系统的访问路径 | [接线与控制器来源](../../analysis/gpio72/ARCHITECTURE.md) |
| [tb.sv](tb.sv) | 发送任务，检查清零、顺序、结果及保护区 | [复核脚本](../../analysis/gpio72/verify.py) |

[build.py](build.py) 默认选择 P7 的处理器控制器，对应 [results.log](../../analysis/gpio72/results.log) 的四种装载方式。指定 `--upstream` 时改用上游 E203 控制器，对应 [upstream.log](../../analysis/gpio72/upstream.log)。两份记录都使用 `worst` 与 `base`，核对周期时还需匹配控制器和发送节拍。
