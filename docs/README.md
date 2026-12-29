# 技术文档与版本索引

[仓库首页](../README.md) · [赛题要求](requirements.md) · [参赛文件](archive/README.md) · [设计图与版图](stream72/README.md)

[识别短片](stream72/animation/studio/README.md)跟踪一条语音从输入到输出关键词的过程。查阅具体数值时，[第 1 至 9 节](stream72/animation/README.md#1-处理器发令)给出蜂鸟 E203 启动第 2 层 FC1 后的整机时序，[第 10 至 12 节](stream72/animation/README.md#10-读回与激活)沿用同一次计算的结果，说明主机如何完成分类。[三维版图](stream72/animation/README.md#三维版图)可查启动位和写回数据位所在的金属层与过孔。

## 参赛版与 Stream72

两套设计都由蜂鸟 E203 调度，输出矩阵均为 99 × 256。早期材料中的 Dense1 和源码中的 FC1 指同一个线性层。区分文档时，可先查输入由谁写入共享 SRAM，再查处理器如何发起计算。

| 对照项 | 参赛版 | 赛后 Stream72 |
|:---|:---|:---|
| 装载与启动 | 固件轮询 GPIO，逐字写入共享 SRAM，通过 NICE 指令启动 | 固件写控制寄存器，DMA 分组装载，已到达的数据可提前读取 |
| 计时依据 | [设计报告](archive/KWT-FC1-report.pdf)表 16 统计 12 项固定任务，从首个 GPIO 装载请求至最后一次写回应答 | [验证目录](../analysis/stream72/README.md#测试集与计时范围)分别列出 24 项固定、12 项语音及 7,200 项逐层任务 |
| 综合与功耗 | SMIC 40 nm HVT。[提交版与综合更新版](archive/README.md#两次综合的结果)对应两份网表，开关活动来源不同 | Nangate45 典型角。[整机映射](../analysis/stream72/arrays.json)用于阵列比较，[布线后分析](../analysis/stream72/chip.json)用于检查整机时序 |
| 查阅入口 | [赛时设计与数据来源](../CONTEST.md) · [答辩演示](archive/KWT-FC1-defense.pptx) | [硬件](../soc/stream72/README.md) · [数值参考](../reference/README.md) · [验证](../analysis/stream72/README.md) · [物理设计](../physical/stream72/README.md) |

[赛题指南](赛题介绍.pdf)规定任务范围、存储和总线约束。[模型论文](模型论文.pdf)介绍 KWT 的编码器结构。两者在本项目中的对应关系见[本科组任务、计时与评分方法](requirements.md)。

## 仓库来源与演进

GitHub 标注的上游是参赛团队的早期协作仓库。共同提交 `951ec030` 已包含独立计算核、数值模型和测试向量。本仓库随后接入 E203，并围绕装载、写回和整机物理实现继续开发。下表中的提交号可以在 Git 历史中定位到相应阶段。

| 来源与阶段 | 提交 | 在现行工程中的位置 |
|:---|:---|:---|
| 共同版本中的 v4.3 计算核 | `951ec030` | [点积](../soc/stream72/rtl/kwt43_dot.sv)、[解码](../soc/stream72/rtl/kwt43_unpack.sv)、[量化](../soc/stream72/rtl/kwt_quantize.sv)和[分层参数](../reference/py/profile42.json) |
| P7、P8 系列的 E203 集成 | `46017985`、`36309280`、`40c6d0db` | [子系统顶层](../soc/stream72/platform/e203_subsys_top.v)、[链接脚本](../soc/stream72/firmware/link.ld)、[流水乘法器](../soc/stream72/rtl/kwt_mul16_pipe.sv) |
| Stream72 的调度和写回 | `c92397ba`、`ef9be452` | [固件](../soc/stream72/firmware/stream.S)写寄存器启动，[装载器](../soc/stream72/rtl/fc1_loader.sv)按包确认进度，[共享 SRAM 控制器](../soc/stream72/platform/kwt_shared_sram.sv)支持同周期写应答 |
| 整机实现与阵列比较 | `2d5c53fa`、`741e0143` | [整机时序与逻辑等价性](../analysis/stream72/chip.json)、[三种阵列与两组对照](../analysis/stream72/README.md#固定任务的阵列对照)、[版图原色视图](stream72/README.md#klayout-原色视图) |

[MGPR 与 KWT-Stream-Engine](../analysis/refs/README.md) 是另行复现的两项开源设计。前者提供同一组浮点输入下的误差、装载量和整机周期对照，后者用于核对总线写应答与装载进度。两者的源码版本、测试平台和计时起点在复现记录中分别列明。

下面两条命令比较共同版本与阵列实验发布时的文件。第一条检查沿用的计算核及量化参数，第二条列出同一时期的整机源码、实验记录和物理设计变动。命令使用当时的路径，需要本地有相应的提交历史。

```bash
git diff --stat 951ec030 741e0143 -- v4.3/rtl v4.3/py/profile42.json
git diff --stat 951ec030 741e0143 -- soc/stream72 analysis/stream72 physical/stream72
```

## 历史版本

在 GitHub 文件列表上方选择 `archive/kwt-history` 分支。该分支的首页按版本列出工程，`docs/README.md` 按文档用途列出对应文件。以下路径均相对于归档分支。

| 查阅内容 | 归档路径 | 版本关系 |
|:---|:---|:---|
| 早期基线及乘法流水 | `v1/README.md`、`v2/REPORT_V1_V2.md`、`vm_eda/REPORT.md` | 前两份说明电路变化，第三份记录 fix1 的验证条件 |
| 独立计算核 | `v3/`、`v3.1/`、`v4/`、`v4.1/`、`v4.2/`、`v4.3/` | 各版的 `ARCHITECTURE.md` 说明结构，`RESULTS.md` 汇总测量，`SERVER_GUIDE.md` 与 `SERVER_RESULTS.md` 分别记录命令和当次结果 |
| v4.3 独立核与 P7 整机 | `VERIFICATION.md`、`soc/p7/README.md` | 两者都压缩写回。独立核从 NICE 握手开始计时，整机计入装载 |
| P8 至 P8.3 与 GPIO72 | `HISTORY.md`、`docs/development.md`、`analysis/gpio72/README.md` | 历史说明梳理完整矩阵写回和装载方式，开发指南只对应 P8.3，GPIO72 另列握手与节拍试验 |
| 早期演示稿和过程材料 | `docs/archive/KWT-r8.pptx`、`03_过程与分析/README.md` | r8 演示稿讲解独立核。赛时 GPIO 方案见本分支的[正式答辩稿](archive/KWT-FC1-defense.pptx) |

本地已有仓库时，可直接读取归档中的文件，当前工作目录保持原状。

```bash
git fetch origin archive/kwt-history
git show FETCH_HEAD:docs/README.md
git show FETCH_HEAD:v2/README.md
```
