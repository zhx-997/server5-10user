# FC1 门级功耗与单任务能耗

[项目首页](../../../README.md) · [28 宏映射](../packed.md) · [整机激励](https://github.com/zhx-997/server5-10user/actions/runs/51764214698) · [修复后网表](https://github.com/zhx-997/server5-10user/actions/runs/51763086395) · [四项门级回放](https://github.com/zhx-997/server5-10user/actions/runs/51764707673) · [日志摘录](../reports/replay.log)

**同一批 FC1 任务中，每项平均节省 33.08 µJ。** 采用公开 Nangate45 典型角和 150 MHz 理想时钟。局部 SRAM 从 72 个宏改为 28 个后，NICE 核估算功耗减少 **31.14%**。加入相同的入口仲裁和 512 KiB 共享 SRAM，三个模块合计减少 **10.33%**。这三块以外的 E203 处理器、其余互连和存储另计。

| 统计范围 | P8.3 功耗（mW） | 28 宏功耗（mW） | P8.3 能耗（µJ/任务） | 28 宏能耗（µJ/任务） | 变化 |
|---|---:|---:|---:|---:|---:|
| NICE 核，含局部 SRAM | 120.2175 | 82.7873 | 106.244 | 73.164 | −31.14% |
| NICE 核和入口仲裁 | 120.2817 | 82.8515 | 106.300 | 73.221 | −31.12% |
| 上述两块加共享 SRAM | 362.3873 | 324.9571 | 320.264 | 287.185 | −10.33% |

每行均为独立的统计范围。24 项任务共 3,181,541 拍，平均每项 883.7614 µs。单任务能耗（µJ）为平均功耗（mW）乘以 883.7614 µs 再除以 1000。共享 SRAM 在 28 宏版的三块合计功耗中占 74.50%，因此加入它后，相同的节能量对应较低的降幅。

## 分模块结果

| 网表 | 内部功耗（mW） | 开关功耗（mW） | 漏电（mW） | 总功耗（mW） | SAIF 已标注引脚 | 缺失 |
|---|---:|---:|---:|---:|---:|---:|
| P8.3 NICE | 85.41171 | 3.63779 | 31.16804 | 120.21754 | 1,342,249 | 0 |
| 28 宏 NICE | 58.46218 | 3.70905 | 20.61606 | 82.78730 | 1,341,867 | 0 |
| 共用入口仲裁 | 0.03408 | 0.00987 | 0.02025 | 0.06420 | 2,270 | 0 |
| 共用 512 KiB SRAM 及控制器 | 138.11138 | 1.51302 | 102.48117 | 242.10557 | 33,491 | 0 |

四次回放的 SAIF 报告均无 `STA-2402` 告警。全覆盖指这四份分块网表中 OpenSTA 统计的所有引脚。相对 P8.3，28 宏版 NICE 的开关功耗增加约 0.071 mW，内部功耗和漏电分别减少约 26.950 和 10.552 mW。总值使用原始报告的未舍入数据计算。

## 为什么合并 SRAM 会省电

公开 [fakeram45 宏库](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/f18d8364c46bb0ae678444d3eb4195a6b0f81ba2/flow/platforms/nangate45/lib) 为 `clk` 的上升和下降沿各给出一个固定内部能量值。这四个宏的时钟项均没有 `when` 条件。当前网表始终送入时钟，片选关掉时也有这部分开销。

| 从宏库独立计算 | 72 个局部宏 | 28 个局部宏 | 128 个共享宏 |
|---|---:|---:|---:|
| 宏时钟引脚内部功耗（mW） | 41.938368 | 14.726986 | 136.949760 |
| 宏漏电（mW） | 17.486352 | 6.924659 | 102.101248 |
| 两项合计（mW） | 59.424720 | 21.651645 | 239.051008 |

以 1024×32 宏为例，上升和下降沿各为 3,566.4 fJ。128 个共享宏的时钟引脚内部功耗为 `128 × 2 × 3566.4 fJ × 150 MHz = 136.94976 mW`。再计入漏电就占共享存储模块功耗的 **98.74%**。这里的时钟引脚内部功耗已计入 OpenROAD 的 Macro 行，区别于时钟树的缓冲和布线功耗，汇总时只计一次。

局部宏只看时钟和漏电两项，分别减少 27.2114 mW 和 10.5617 mW。其余差额来自标准单元、缓冲以及其他宏引脚的活动。这个分解依赖库中对时钟能量的建模，换用赛方宏库时应重新提取。

## 从固件执行到门级活动

1. [整机运行](../../../soc/p8/run.py)让 E203 执行仓库固件。在同一批 `worst` 和 `base` 各 12 层任务上，逐项比较 P8.3 已归档的周期、流量和定点输出。记录各模块的输入和[参考输出](oracle.sv)。从装载起点计至最后一次 NICE 写回应答，排除之后的轮询和读回检查。逐个核对三个模块共 384 个非时钟输入位的高电平拍数和跳变次数。
2. [导出](extract.sh) Yosys 映射并经 OpenROAD 修复后的网表。以同一份 Yosys JSON 生成仿真连接和功耗网表，将实例改为无歧义的短名。还原导出时省略的常量驱动，校验 [ICB 主接口](../../../soc/p8/rtl/kwt43_icb_master.sv) 的固定 32 位传输宽度。对比各模块的实例、面积和引脚总数。
3. [网表转换](prepare.py)读取同版 Liberty 的组合逻辑函数，按拓扑顺序排布。用 [C++](sim.cpp) 同时回放 24 条独立任务，逐拍模拟触发器和单端口同步 SRAM。参考输出仅用于比对。逐拍核对控制、握手和有效载荷，读命令忽略写数据，无效周期忽略未使用的载荷。两个 NICE 版本使用同一批输入，各自校验 24 条指令、161,710 笔读和 304,128 笔写。
4. 每项任务独立从复位开始。共享存储经命令口预写上一任务的两个邮箱编号。入口仲裁与共享存储另回放计时开始前的 128 拍，恢复在途请求。所有预热均排除在计数之外。任务间没有人为拼接的跳变。未复位的内部状态从确定的二值开始，跨层保留的无效数据可能影响少量切换。
5. [生成 SAIF](saif.py)时，数据引脚每拍采一个稳定值，时钟及其缓冲、反相网络按 50% 占空比和每拍两次跳变处理。[OpenROAD](power.tcl) 读取 SAIF 后，检查 `unannotated` 为零、修复后面积相同、功耗分项求和一致且未报告 `STA-2402`。在归档复核时还用旧报告中的已标注和未标注引脚总和核对本次覆盖范围。

## 如何理解数值

- 采用 Nangate45 TT、公开 fakeram45 模型和 150 MHz 理想时钟，布局前分块估算。模型使用输入过渡时间 0.1 ns、输出负载 3.898 fF。两个版本共用相同的入口仲裁和 512 KiB 共享 SRAM 电路及激励，各回放一次。
- 用每个模块的平均功耗乘以同一窗口的平均任务时长。分块相加保留各自的端口负载，缺少跨模块线网的实际寄生参数。单拍采样忽略拍内毛刺，未计入布局布线后的寄生和实际时钟树。
- 赛题需要 E203、完整互连和存储等整机范围，还需指定工艺库、正式任务集及精度验证。这里比较的是同一模型下两种存储映射。旧的输入活动传播实验在[原报告](../packed.md)中单列。

## 复核与重跑

仓库根目录下运行以下两条命令，仅用 Python 标准库。第一条检查原版和新映射的层级记录、时序及面积，第二条从[门级日志摘录](../reports/replay.log)读取四份报告，校验读写总数、标注覆盖率、面积、宏漏电和功耗分项，并计算各统计范围的单任务能耗。

```bash
python3 analysis/ppa/verify_packed.py
python3 analysis/ppa/verify_replay.py
```

从对应的 ORFS 检出目录独立核算宏时钟功耗与漏电，运行 `python3 analysis/ppa/verify_replay.py --lib orfs/flow/platforms/nangate45/lib`。

完整重跑需要 Linux、Verilator、Icarus Verilog、Yosys、支持 C++20 的 g++ 和支持逐引脚 SAIF 的 OpenROAD。各工具、E203 源码、工艺库版本与安装命令见下列工作流。

归档或校验脚本更新时，GitHub Actions 自动复核已保存的报告。工作流出现在默认分支后，可通过 GitHub Actions 手动触发。

1. 在同一分支上运行 [FC1 replay vectors](../../../.github/workflows/fc1-capture.yml) 和 [FC1 replay netlists](../../../.github/workflows/fc1-netlists.yml)。用同一代码版本，分别记录两条运行链接末尾的数字。
2. 在 [FC1 SAIF gate replay](../../../.github/workflows/fc1-replay.yml) 中将 `vectors` 填为第一条编号，`netlists` 填为第二条编号。工作流检查来源、分支和 SHA-256 清单，再用各自的网表重跑。输入工件保留 7 天，四份报告保留 14 天。归档摘录随 Git 提交长期保存。
3. 本地重放时，在仓库根目录放好同版 `orfs` 目录，将 `fc1-replay` 解压到 `build/vectors/`，将 `netlists-p83` 或 `netlists-packed` 对应工件解压到 `build/netlists/`。以下以新版 NICE 为例。基线将 `packed` 改为 `p83`，并依次指定 `kwt_nice_core`、`kwt_system_ingress` 或 `kwt_shared_sram`。每次使用独立的干净工作目录。

```bash
bash analysis/ppa/replay/run.sh packed kwt_nice_core prepare
bash analysis/ppa/replay/run.sh packed kwt_nice_core measure
```

运行产物在 `build/replay/<版本>-<模块>/`。依次查看 `simulation.rpt` 的逐拍核对结果、`counts.rpt` 的 SAIF 记录、`coverage.rpt` 的标注报告、`power.rpt` 的瓦数和 `result.rpt` 的毫瓦与微焦数。

## 从源代码生成输入工件

在已装好上述工具和依赖的 Linux 环境中，也可以直接运行下列命令。在仓库根目录准备同版的 `hbird/` 与 `orfs/`，使用新的构建目录。每个版本生成独立的一组网表，先完成基线回放，再运行新版。

```bash
set -euo pipefail
test ! -e build && test ! -L build || { echo 'Use a fresh checkout'; exit 1; }
mkdir -p build/vectors/samples
python3 -B soc/p8/run.py hbird/rtl/e203 --gate-oracles --packed-sram --restore-vectors \
    --samples build/vectors/samples | tee build/vectors/packed.log
python3 analysis/fc1/compare.py build/vectors/packed.log
python3 analysis/ppa/activity.py build/vectors/packed.log build/vectors/samples
for block in kwt_nice_core kwt_shared_sram kwt_system_ingress; do
    cmp "analysis/ppa/activity/$block.csv" "build/vectors/samples/$block.csv"
done
(cd build/vectors && sha256sum samples/*.samples packed.log > inputs.sha256)
for variant in p83 packed; do
    bash analysis/ppa/replay/extract.sh "$variant"
    mv build/replay-in "build/netlists-$variant"
    ln -s "netlists-$variant" build/netlists
    blocks=(kwt_nice_core)
    if [[ "$variant" == p83 ]]; then blocks+=(kwt_system_ingress kwt_shared_sram); fi
    for block in "${blocks[@]}"; do
        bash analysis/ppa/replay/run.sh "$variant" "$block" prepare
        bash analysis/ppa/replay/run.sh "$variant" "$block" measure
    done
    unlink build/netlists
done
```
