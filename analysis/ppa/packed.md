# P8.3 的 28 宏 SRAM 映射

[项目首页](../../README.md) · [原版测量条件](README.md) · [RTL 与复核脚本](packed/) · [整机仿真](https://github.com/zhx-997/server5-10user/actions/runs/51757364208/job/160004198225) · [工艺映射](https://github.com/zhx-997/server5-10user/actions/runs/51757364208/job/160004198523)

同一组 24 项 FC1 任务仍用 **3,181,541 拍**，NICE 核和入口仲裁的面积合计从 **0.971405 降到 0.759837 mm²**。节省来自局部存储的字宽和深度选择。处理器、32 位 System Bus、512 KiB 共享 SRAM、8 × 16 阵列、量化与固件沿用 P8.3。复现时添加 `--packed-sram` 选择本实验，默认命令继续使用原版。

## 哪些数据能合到一起

P8.3 使用 32 位公开宏承载 16 位数据，每个字的高半部空置。合并的条件是同组数据在同一拍访问同一地址，而且共享读写方向和写使能。两页缓冲之间会同时读写，所以每页仍有独立的单端口存储器。

| 局部存储 | P8.3 公开映射 | 本实验 | 读写方式 |
|---|---|---|---|
| X 输入 | 8 × 1024×32 | 4 × 1024×32 | 相邻两行合成一个字。每拍最多写四行，读八行 |
| W 权重 | 32 × 128×32 | 16 × 64×32 | 相邻两列合成一个字。每页八个宏，地址为 0 至 63 |
| Y 结果 | 32 × 128×32 | 8 × 128×64 | 四列共用一个字。每页四个宏，保持每次读写 256 位 |
| 物理容量 | 64 KiB | **28 KiB** | X、W、Y 分别为 16、4、8 KiB。矩阵维度及每拍有效数据量保持原样 |

按行号从零计，X 的最后一组只有第 96、97、98 行。原版跳过第 99 行，新版在对应的空半字写零。有效矩阵仍是 99 行。请求在下降沿锁存，SRAM 在上升沿采样。读页选择与结果同步，停顿时保持读数据。仿真对每个物理宏检查同拍读写冲突。

[组合方式](packed/banks.sv) · [同步读模型](packed/sim.sv) · [并排测试](packed/tb.sv) · [按映射网表清点宏](packed/count.py)

## 同条件比较

以 [P8.3](https://github.com/zhx-997/server5-10user/tree/08729fc176f925e9c196f141b56ccb55a5ab1025) 为参考，采用同一版 Yosys、OpenROAD、Nangate45 TT 和 [ORFS fakeram45](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/f18d8364c46bb0ae678444d3eb4195a6b0f81ba2/flow/platforms/nangate45/lib)。采用 150 MHz 理想时钟，建立和保持不确定度为 0.300 ns 和 0.100 ns。各模块单独综合并修复保持时间，面积包含模块内部缓冲。共享存储单列。

| 指标 | P8.3 | 28 宏映射 |
|---|---:|---:|
| SRAM 宏面积，按 Liberty 求和 | 342,176.016 µm² | 129,311.112 µm² |
| SRAM 宏漏电，按 Liberty 求和 | 17.486352 mW | 6.9246592 mW |
| NICE 核面积，已含局部 SRAM | 0.970581 mm² | 0.759013 mm² |
| 入口仲裁面积 | 0.000824 mm² | 0.000824 mm² |
| NICE 核加入口仲裁 | 0.971405 mm² | **0.759837 mm²（−21.78%）** |
| NICE 核最大 / 最小延迟余量 | +1.562369 / +0.010236 ns | +1.633908 / +0.010236 ns |
| 总周期，worst / base | 1,534,739 / 1,646,802 | 1,534,739 / 1,646,802 |
| 150 MHz 折算吞吐 | 1,131.53 任务/秒 | 1,131.53 任务/秒 |

三个模块修复后的最大和最小延迟 TNS 都为零，过渡时间、负载、扇出和约束检查的诊断数均为零。NICE 核最小余量约 10 ps，接近修复目标。更换工艺角或时钟网络时需要复测。

**面积。** 内部 SRAM 面积减少 212,864.904 µm²（62.21%）。包括缓冲的其余部分合计增加约 1,297 µm²，两项相抵后节省 211,568 µm²。面积按修复后 OpenROAD 的总值计，宏已包含在内。

**原始输入标注实验。** 对四种宏分别用实例数乘以 Liberty 的 `cell_leakage_power`，相加后与 OpenSTA 的 Macro 行漏电项核对。局部 SRAM 估算漏电减少 **60.40%**。NICE 核功耗读数从 184.0711 到 145.0030 mW。两个版本都有 `STA-2402` 告警，活动传播 50 轮后未收敛。新版还有 1,341,733 个引脚缺少直接活动标注，这组总功耗值仅供排查。评估整机单任务能耗还需要相同计时窗口下处理器、互连及存储在内的门级活动。

**逐引脚门级回放。** [新实验](replay/README.md)使用同一批 24 项任务和修复后的网表，四个分析任务均达到 100% 引脚标注，均无 `STA-2402`。NICE 核平均功耗从 120.22 降至 82.79 mW（−31.14%）。计入入口仲裁和共享 SRAM 后，三块合计每项从 320.26 降至 287.18 µJ（−10.33%）。该范围尚缺 E203 处理器及其余互连等整机模块。

**数据一致性。** 并排仿真分别核对了 14,404 个输入、17,232 个权重、22,864 个结果半字，另一次同页冲突测试按预期报错。两个固定向量集共 24 项 FC1 任务，逐字读回 304,128 个 32 位字，并与定点模型对照。每层周期、累计装载量、两组总读请求数与 P8.3 一致。三个模块共 384 个输入位在任务窗口中的电平和跳变计数分别与归档 CSV 一致。

**适用范围。** 这是公开 45 nm 模型下的一种存储映射。赛用 RAMSP128X16 和 RAMSP1024X16 的接口宽度为 16 位，使用它们时应保留原绑定。此处的面积降幅适用于表中两组公开宏。整机跨模块时序、赛用工艺功耗和官方 600 样本精度仍须分别验证。

## 复现

下列前两条命令仅依赖 Python 3，读取[整机记录](../fc1/packed.log)和[综合记录](reports/packed.log)，并与仓库内的 P8.3 摘录比较。传入公开工艺库目录还会核对四种宏的面积与漏电参数。其余命令的工具版本与两个外部仓库的提交号见[工作流](../../.github/workflows/fc1-packed.yml)。

```bash
python3 analysis/ppa/verify_packed.py
python3 analysis/ppa/verify_replay.py
python3 analysis/ppa/verify_packed.py orfs/flow/platforms/nangate45/lib
python3 analysis/ppa/packed/test.py
python3 -B soc/p8/run.py hbird/rtl/e203 --packed-sram --restore-vectors --samples build/samples
bash analysis/ppa/run.sh orfs/flow/platforms/nangate45 --packed-sram
python3 analysis/ppa/packed/accept.py build/ppa-packed/metrics.rpt
```

默认综合目录是 `build/ppa`，本实验输出到 `build/ppa-packed`。工作流另外比较逐层记录和三个端口活动文件，发现差异即失败。
