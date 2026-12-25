# FC1 综合、时序和功耗复核

[项目首页](../../README.md) · [赛题要求](../../docs/requirements.md) · [开发指南](../../docs/development.md) · [脚本](run.sh)

[28 宏 SRAM 对照实验](packed.md)在相同的 150 MHz 时钟、接口预算和公开库下，进一步比较存储字宽和深度。默认命令保留下文的 P8.3 基线，复现实验时传入 `--packed-sram`。

[修复后网表的逐引脚 SAIF 回放](replay/README.md)比较 P8.3 和 28 宏映射。四份分块报告均无缺失引脚或活动传播告警。NICE 核估算功耗从 120.22 降至 82.79 mW。加上入口仲裁和共享 SRAM，平均每项从 320.26 降至 287.18 µJ。下文保留 P8.2 与 P8.3 的原始输入活动实验。

## 这次测了什么

比较赛后 P8.2 与 P8.3，基线是 [88f4f11](https://github.com/zhx-997/server5-10user/tree/88f4f11addfd56655ec37b5a7402130cc65d3c3b)。两版均用公开的 Nangate45 典型角（1.1 V，25 °C）、同一批 45 nm 存储模型和同一份接口时序预算。综合范围分为 NICE 核、系统入口仲裁与共享存储子系统。各模块分别综合，跨模块路径须在赛用顶层另做 STA。

本次用 Yosys 0.33 映射标准单元，用 OpenROAD 内置的 OpenSTA 检查最大、最小延迟和功耗。工具与库由[工作流](../../.github/workflows/fc1-ppa.yml)固定，报告使用纳秒、平方微米和瓦。下表面积除以 10⁶ 换算到 mm²，功耗乘 10³ 换算到 mW。

## 结果速查

| 统计范围 | P8.2 | P8.3 | 相对变化 |
|---|---:|---:|---:|
| 映射后、缓冲修复前的 NICE 标准单元面积 | 0.704949 mm² | 0.576002 mm² | −18.29% |
| 修复后 NICE 含 72 个内部存储宏 | 1.109536 mm² | 0.970581 mm² | −12.52% |
| 修复后 NICE 加入口仲裁 | 1.110360 mm² | **0.971405 mm²** | **−12.51%** |
| 同一组 24 项 FC1 的总周期 | 3,181,541 | 3,181,541 | 0 |
| 150 MHz 折算吞吐（任务/秒） | 1,131.53 | 1,131.53 | 0 |

面积节省为 138,955 µm²。按这两个模块的面积相加，距 2.25 mm² 还有 1.278595 mm²。更换工艺、补齐顶层接口胶合逻辑和重做跨模块缓冲会改变总量。共享存储子系统包含复用宏与外围选择逻辑，下表单列。若某段外围逻辑在赛用顶层属于新增功能，应将其增量纳入计分面积。

| P8.3 模块 | 面积 (mm²) | 最差最大延迟余量 (ns) | 最差最小延迟余量 (ns) | 两类 TNS (ns) | 电气违例数 |
|---|---:|---:|---:|---:|---:|
| NICE 核 | 0.970581 | +1.562369 | +0.010236 | 0 / 0 | 0 |
| 系统入口仲裁 | 0.000824 | +3.730150 | +0.010895 | 0 / 0 | 0 |
| 共享 SRAM 子系统 | 2.110189 | +3.959694 | +0.011149 | 0 / 0 | 0 |

三个模块最初的最小延迟余量均为 −0.319437 ns。保留复位解除检查，按 10 ps 目标余量补保持缓冲。共享 SRAM 首轮修复还剩 4 处过渡时间违例，第二轮为过渡时间和负载各留 10% 余量，再复查保持。最终三份 `check_setup` 诊断均为空，检查的最大过渡时间、电容及扇出均无违例。最小余量接近修复目标，换快角、时钟树或互连寄生后需要重新检查。

[两版复现实验](https://github.com/zhx-997/server5-10user/actions/runs/51747131155) · [P8.2 摘录](reports/p82.log) · [P8.3 摘录](reports/p83.log) · [首次缓冲修复记录](https://github.com/zhx-997/server5-10user/actions/runs/51746271328)

## 乘法器改动

[单元输入](../../v4.3/rtl/kwt43_dot.sv)已经把 X 的第 0 位和 W 的第 2 至 0 位清零。[专用乘法器](../../soc/p8/rtl/kwt_mul16_pipe.sv)把这两项分别算术右移 1 位和 3 位。设得到的有符号数为 x 和 w，令 L 为 w 的低 5 位无符号值，H 为其余 8 位有符号值。于是 `w = 32H + L`，最终乘积为 `16 × (xL + 32xH)`。

第 1 拍锁存 15 位 x 和 13 位 w，第 2 拍产生两个全精度部分积，第 3 拍合并中间 11 位并存进位，第 4 拍合并高位，末端补回四个零。复位和清空仅作用于有效位与末项标记。无效数据由有效位屏蔽。输入对齐在仿真时由断言检查。通用乘法器保留在 [v4.3](../../v4.3/rtl/kwt_mul16_pipe.sv)，通过 P8 的文件优先级选择专用实现。

## 统一分析条件

| 项目 | 取值 |
|---|---|
| 时钟 | 6.666666667 ns，建立与保持不确定度分别为 0.300、0.100 ns |
| 接口 | 输入最大 / 最小 1.000 / 0.100 ns，输出最大 / 最小 1.000 / −0.100 ns |
| 边沿和负载 | 输入及理想时钟过渡时间 0.100 ns，输出 3.898 fF |
| 内部 SRAM | 8 个 1024 × 32，64 个 128 × 32，数据端使用低 16 位。面积与功耗按完整宏计 |
| 共享 SRAM | 独立统计 128 个 1024 × 32 和选择逻辑，容量 512 KiB |
| 时序范围 | 单一典型角，布局前估算。复位释放保留 recovery / removal 检查，无假路径和多周期例外 |

[存储模型](memory.sv)使用 ORFS 的 fakeram45。内部存储的逻辑容量为 32 KiB，公开模型物理位数为两倍。8 个大宏与 64 个小宏按 Liberty 面积合计 342,176.016 µm²。Yosys 的 Chip area 对该绑定方式仅统计标准单元。OpenROAD 报告包含宏，直接读取其总面积即可。与 2.25 mm² 预算对照时计入 NICE 和新增仲裁，复用的共享 SRAM 单列。

## 单个乘法器的门级活动

同一组 [6,144 对操作数](lane/stimulus.py)分别驱动两版映射网表。在 worst 和 base 的每一层，按冻结量化配置取输出坐标 (0, 0)、(24, 85)、(64, 170)、(98, 255) 的 64 对输入和权重。按行列从零开始编号，连续送入 96 个点积。两版都在[相同的输入掩码](lane/align.v)下展平、映射和仿真。[测试平台](lane/tb.sv)逐拍比较有符号乘积、有效位和末项标记，并导出门级 VCD。

| 单元实验 | P8.2 | P8.3 |
|---|---:|---:|
| 乘积逐个比对 | 6,144 / 6,144 | 6,144 / 6,144 |
| VCD 标注引脚 / 总数 | 5,773 / 5,773 | 5,702 / 5,702 |
| 单个乘法器面积 (µm²) | 2,364.208 | 2,287.600 |
| 内部功耗 (mW) | 0.327216 | 0.319558 |
| 开关功耗 (mW) | 0.163052 | 0.163060 |
| 漏电 (mW) | 0.049298 | 0.048781 |
| 合计 (mW) | **0.539566** | **0.531398** |

同输入下单个乘法器面积降低 **3.24%**，功耗估算降低 **1.51%**。两版 VCD 均覆盖全部引脚，均无活动收敛警告。这里测的是高利用率连续发射，使用零延迟逻辑仿真与理想时钟。真实整机有气泡、片上存储、时钟树和互连，整核综合也采用不同的层次优化方式。面积、功耗变化率分别按对应网表计算。

[门级实验](https://github.com/zhx-997/server5-10user/actions/runs/51752818838) · [两版日志](reports/lane.log) · [测试入口](lane/run.sh)

## 分模块的输入活动与功耗

以 [E203 整机回归](https://github.com/zhx-997/server5-10user/actions/runs/51749500010)的装载开始到最后写回应答为窗口。[采样模块](../../soc/p8/tb/fc1_sample.sv)每拍记录端口。[转换脚本](activity.py)按任务核对层号、拍号和长度，分别统计高电平拍数、相邻拍翻转次数。任务边界之间不计虚构跳变。两版使用相同的 P8.3 输入活动率，控制外部激励差异。

| 模块 | 非时钟输入位 | 记录翻转数 | 内部 (mW) | 开关 (mW) | 漏电 (mW) | P8.3 合计 (mW) |
|---|---:|---:|---:|---:|---:|---:|
| NICE | [134/134](activity/kwt_nice_core.csv) | 9,702,462 | 128.6613 | 24.2680 | 31.1417 | 184.0711 |
| 入口仲裁 | [178/178](activity/kwt_system_ingress.csv) | 18,892,605 | 0.0391 | 0.0107 | 0.0203 | 0.0700 |
| 共享 SRAM | [72/72](activity/kwt_shared_sram.csv) | 40,131,448 | 138.1090 | 1.5711 | 102.5019 | 242.1819 |

**功耗表只供排查。** [标注脚本](annotate.tcl)逐名核对 384 位非时钟输入。内部寄存器和组合引脚由工具推算，P8.3 的 NICE 核有 1,342,115 个引脚缺少直接标注。两版三个模块均报告 `STA-2402`，寄存器活动传播在 50 轮后仍未收敛。NICE 读数从 205.9655 到 184.0711 mW，数值相差 10.63%。这里保留原始读数与告警，项目性能结论采用逐字回归、面积与时序数据。整机功耗另需 E203、互连与全部存储的同窗口门级活动。

## 比赛判据

《[赛题指南](../../01_核心参考/赛题介绍.pdf)》印刷页 11–12 要求同一冻结配置、统一库和工艺条件。计分面积包括所有新增加速器、接口和内部 SRAM。功耗需在相同的装载至写回窗口内，使用 SAIF 或 VCD 覆盖 E203、加速器、互连和存储，报告动态功耗、漏电与映射覆盖率。能耗按总能量除以任务数计分，组内最低合格单任务能耗用于确定分数。指南没有给出固定的毫瓦及格线。

赛用 SMIC40 的核验需要指定的标准单元、RAMSP128X16 和 RAMSP1024X16 宏、整机存储及时钟环境。上面的公开工艺实验用于比较版本。官方精度另用 600 条样本对照指定浮点网络，取 12 层中最大的 NRMSE，门槛为 3%。本仓库的 RTL 逐字对照采用定点参考。


## 复现

GitHub Actions 内可手动运行 [FC1 open-library timing and power](../../.github/workflows/fc1-ppa.yml) 和 [FC1 multiplier gate activity](../../.github/workflows/fc1-lane.yml)。前者分别检出固定的 P8.2 与当前版，用相同脚本映射。后者通过源文件选择器比较归档的通用乘法器与专用版本。两个工作流均使用 Ubuntu 24.04。OpenROAD 版本为 `26Q4-4849-gaa87c1b836`，安装包校验值见工作流。

本地按[开发指南](../../docs/development.md)准备工具与仓库，在仓库根目录执行。OpenROAD 需安装上述版本，示例只下载公开模型。

```bash
set -euo pipefail
git clone --filter=blob:none --no-checkout https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts.git orfs
git -C orfs sparse-checkout set flow/platforms/nangate45
git -C orfs checkout --detach f18d8364c46bb0ae678444d3eb4195a6b0f81ba2
bash analysis/ppa/run.sh orfs/flow/platforms/nangate45
cat build/ppa/metrics.rpt
bash analysis/ppa/lane/run.sh p82
cp build/lane/power.rpt build/lane/p82.rpt
bash analysis/ppa/lane/run.sh current
```

分模块输出位于 `build/ppa/<模块名>/`。查 `max.rpt` 和 `min.rpt` 的起点、终点与时序余量，查 `electrical.rpt` 和 `coverage.rpt` 的电气及约束诊断。[报告解析器](check.py)检查面积、功耗分项与端口数量，并把活动传播告警写入 `metrics.rpt`。门级单元的 `build/lane/gate.vcd` 与 `build/lane/power.rpt` 在下一次运行时会覆盖。

如需重新统计模块输入活动，在同一目录准备好 E203 上游源码后执行以下命令。[主分支回归](../../.github/workflows/kwt-p8.yml)还将三个 CSV 与归档文件逐字节比较。

```bash
set -euo pipefail
mkdir -p build/samples
python3 -B soc/p8/run.py hbird/rtl/e203 --restore-vectors --samples build/samples | tee build/fc1.log
python3 analysis/fc1/compare.py build/fc1.log
python3 analysis/ppa/activity.py build/fc1.log build/samples
for block in kwt_system_ingress kwt_shared_sram kwt_nice_core; do
  cmp "analysis/ppa/activity/$block.csv" "build/samples/$block.csv"
done
```

修改调度或接口后，先复核每层装载、读写和结束拍。若计时窗口变化，同步更新 [annotate.tcl](annotate.tcl) 中的总周期检查和归档活动文件，再启动综合。
