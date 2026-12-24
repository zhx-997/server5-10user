# KWT-1 FC1 · P8.1 System Bus

[项目主页](https://github.com/zhx-997/server5-10user) · [开发手册](https://github.com/zhx-997/server5-10user/blob/main/docs/development.md) · [赛题要求](https://github.com/zhx-997/server5-10user/blob/main/docs/requirements.md) · [参赛提交材料](https://github.com/zhx-997/server5-10user/tree/main/docs/archive) · [整机回归](https://github.com/zhx-997/server5-10user/actions/runs/51661716448)

本分支用于整机 RTL 实验。P8.1 保留 32 位系统总线和 512 KiB 单口共享 SRAM，复用同步存储器的读输出，并让 NICE 主接口在消费者就绪时直接转发应答。两组固定向量共 24 项任务，304,128 个完整输出字与定点模型逐位一致。

![SoC 架构](https://github.com/zhx-997/server5-10user/raw/main/docs/architecture.svg)

## 整机性能

| 向量集 | 任务 | P8 周期 | P8.1 周期 | P8 → P8.1 任务/秒 @ 150 MHz | 同频提升 |
|---|---:|---:|---:|---:|---:|
| `worst` | 12 | 2,473,596 | 1,733,580 | 727.69 → 1,038.31 | 42.69% |
| `base` | 12 | 2,644,199 | 1,853,377 | 680.74 → 971.20 | 42.67% |
| **合计** | **24** | **5,117,795** | **3,586,957** | **703.43 → 1,003.64** | **42.68%** |

周期来自公开 E203、实际固件和同步行为 SRAM 的 Verilator 整机仿真。任务包含装载、调度、等待、计算和写回。吞吐按总任务数乘 150 MHz 再除以总周期换算，节省 **29.91%** 周期。两版的输入传输量、NICE 读请求数和完整矩阵字数一致。

[历史 P8 回归](https://github.com/zhx-997/server5-10user/actions/runs/51590851026/job/159455555485) · [P8.1 回归](https://github.com/zhx-997/server5-10user/actions/runs/51661716448/job/159692332584) · [逐层复核脚本](https://github.com/zhx-997/server5-10user/blob/main/analysis/fc1/compare.py)

<details>
<summary>展开 12 层的端到端周期</summary>

| 层号 | worst · P8 | worst · P8.1 | base · P8 | base · P8.1 |
|---:|---:|---:|---:|---:|
| 0 | 202,945 | 143,781 | 226,122 | 161,160 |
| 1 | 199,407 | 139,641 | 218,472 | 152,858 |
| 2 | 203,409 | 142,435 | 221,901 | 155,284 |
| 3 | 204,277 | 143,037 | 222,102 | 155,408 |
| 4 | 199,641 | 139,809 | 216,447 | 151,495 |
| 5 | 197,773 | 138,501 | 214,454 | 150,102 |
| 6 | 200,992 | 140,726 | 216,731 | 151,653 |
| 7 | 209,106 | 146,379 | 213,549 | 149,469 |
| 8 | 209,565 | 146,698 | 213,293 | 149,310 |
| 9 | 208,863 | 146,205 | 224,079 | 156,802 |
| 10 | 211,361 | 147,994 | 226,552 | 158,547 |
| 11 | 226,257 | 158,374 | 230,497 | 161,289 |

每组分别完成两次 ROM 启动。装载总写入为 76,361 / 85,709 字，NICE 读请求为 76,181 / 85,529 笔。每层实际写回 12,672 字，并从总线逐字读回核对。

</details>


## 运行

```bash
git clone https://github.com/riscv-mcu/e203_hbirdv2.git hbird
git -C hbird switch --detach 9f3e34f337f5d0a1236a285871ffa2032491617a
python3 -B soc/p8/run.py hbird/rtl/e203 --restore-vectors
```

[总线仲裁](soc/p8/rtl/kwt_system_ingress.sv) · [进度控制](soc/p8/rtl/kwt_panel_release.sv) · [共享 SRAM](soc/p8/rtl/kwt_shared_sram.sv) · [ICB 主接口](soc/p8/rtl/kwt43_icb_master.sv) · [矩阵写回](soc/p8/rtl/kwt43_writer.sv) · [集成补丁](soc/p8/integration.patch)

## 设计参考

- [gugugugg/kwt-e203-ffn](https://github.com/gugugugg/kwt-e203-ffn) 提供了在原系统地址译码前汇合请求的设计思路。
- [XR097/KWT-Stream-Engine](https://github.com/XR097/KWT-Stream-Engine) 展示了用已提交进度控制计算与装载重叠的方法。
- [Nuclei E203](https://github.com/riscv-mcu/e203_hbirdv2) 提供处理器与系统总线 RTL。P8 复用本仓库的分组传输、乘加与双缓冲模块，新增上游仲裁和全矩阵写回。
