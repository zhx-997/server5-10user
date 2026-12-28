# v4.3 · 四路码流与 8 × 16 独立计算核

[上一版 v4.2](../v4.2/README.md) · [P7 整机](../soc/p7/README.md) · [赛时提交版](../CONTEST.md) · [Stream72](../soc/stream72/README.md)

本目录对应 v4.3 独立核。每次 NICE 指令计算一张 99 × 256 的 Dense1 矩阵，计时从指令被接收开始，包含操作数装载及输出写回应答。与整机集成的分工见[材料划分](../材料划分.md)。

| 相邻版本 | 复用关系与测试边界 |
|:---|:---|
| [v4.2](../v4.2/README.md) | 使用相同的逐层定点参数。[公共 SRAM 接口对照](results/paired_v42.json)在相同的读写条件下比较两版 |
| [P7](../soc/p7/README.md) | 由处理器运行固件，保留压缩写回。整机计时包含外部装载，见[逐层验证报告](../VERIFICATION.md) |
| [P8 系列](../soc/p8/README.md) | 复用阵列与解码模块，改为逐行写回完整矩阵 |
| [Stream72](../soc/stream72/README.md) | 复用点积、解码与量化模块，改用内存映射寄存器和分组 DMA。整机源码以 [build.py](../soc/stream72/build.py) 为准 |

## 独立核测量与复现

接入公共 E203 SRAM 控制器和一周期同步 RAM 时，固定 12 项任务合计 **193,356 个周期**，按 150 MHz 折合 9,309.25 项/秒。独立核映射面积为 1.043554 mm²，150 MHz 慢角建立余量为 +1.466715 ns。600 条输入的最大逐层 NRMSE 为 0.14181%。不同存储接口下的结果见 [RESULTS.md](RESULTS.md)，工艺角和门级活动来源见 [SERVER_RESULTS.md](SERVER_RESULTS.md)。

| 文件或目录 | 内容 |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | 阵列规模、模块协作与总线带宽限制 |
| [rtl/README.md](rtl/README.md) | 15 个正式 RTL 文件及信号、流水和存储职责 |
| [integration/README.md](integration/README.md) | E203 对接、描述符、四路数据格式、C/RV32 接口 |
| [tb/README.md](tb/README.md) | 四种总线、独立计分板、错误与复位、门级测试 |
| [SERVER_GUIDE.md](SERVER_GUIDE.md) | 在服务器直接 make clean/compile/run/waves/verdi/timing/power |
| [py/README.md](py/README.md) | 原始向量、两种独立生成器、语音复测、交付校验 |
| [results/README.md](results/README.md) | 可公开的机器可读测量，不混入网表或工艺库 |
| [packages/README.md](packages/README.md) | rtl/tb/makefile/flow/vectors 五个独立 ZIP |
| [设计沿革](HISTORY.md) · [历史文件](history/README.md) | 前者记录并行度和码流布局的选择，后者区分沿用的材料与本版正式源码 |

[精度公式修订记录](results/metric_fix.json)列出误差计算的边界测试。[源码清单](releases/README.md)登记文件和校验值。[实现记录](implementation/README.md)、[构建目录](build/README.md)和[运行报告](reports/README.md)说明实现产物的来源及保存范围。

公共 E203 SRAM 控制器支持同步读应答与下一条命令在同一周期交接。[各组记录](results/workloads.json)另列随机长等待条件。功耗统计覆盖布局前的加速器和局部 SRAM。包含处理器、共享存储器和互连的整机测量见 [Stream72 功耗分析](../physical/stream72/README.md#4-整机功耗与单任务能耗)。
