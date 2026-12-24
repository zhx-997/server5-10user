# KWT-1 Dense1 Accelerator for RISC-V

[独立核 RTL 与文档](v4.3/README.md) · [P7 系统集成](https://github.com/zhx-997/server5-10user/tree/codex/kwt-soc-eda/soc/p7) · [测试记录](https://github.com/zhx-997/server5-10user/actions/runs/51489162084) · [赛题](01_核心参考/赛题介绍.pdf) · [团队协作仓库](https://github.com/BLVM28/server5-10user)

为蜂鸟 E203 设计的关键词识别加速器。CPU 发出 NICE 自定义指令，硬件计算 KWT-1 前馈网络的第一个线性层 **Y = XW + b**。一次任务处理 99 × 64 的输入和 64 × 256 的权重，共 1,622,016 次乘加，输出 99 × 256 的矩阵。12 个任务各自使用对应层的输入和参数。

- **独立核 v4.3** 在相同 SRAM 端点上用 193,356 拍完成固定的 12 项任务，吞吐为 v4.2 的 **3.68 倍**。综合面积从 0.397 增至 1.044 mm²。
- **P7 集成分支** 按有效长度装载数据，分组发布权重。在 `worst` 向量上，装载写入减少 **69.32%**。联合仿真中 12 层共 **58,547 个有效输出字**逐位匹配参考值。

## 数据如何流过加速器

```mermaid
flowchart TD
  CPU["Hummingbird E203"] -->|NICE| N["指令与任务控制"]
  N --> M["ICB 主接口"]
  M <--> S["32 位共享 SRAM 端口"]
  M --> R["四路 Rice 解码"]
  R --> X["输入 SRAM · 8 条带"]
  R --> W["权重与偏置 · 双页缓冲"]
  X --> P["8 × 16 MAC 阵列"]
  W --> P
  P --> Y["舍入、饱和与输出双缓冲"]
  Y --> E["四路 Rice 编码"]
  E --> M
```

阵列每次处理 8 行输入与 16 列权重。输入与权重均为 16 位定点数，分别保留 11 和 16 位小数。乘积与偏置在 40 位累加器中相加，结果按最近偶数舍入并饱和到 16 位。双页缓冲允许计算当前列组时准备下一组数据。

[架构与数值格式](v4.3/ARCHITECTURE.md) · [独立核结果与测试条件](v4.3/RESULTS.md) · [综合与时序记录](v4.3/SERVER_RESULTS.md)

## 实验一 · 扩大阵列的收益与代价

| 指标 | v4.2 | v4.3 |
|---|---:|---:|
| MAC 阵列 | 4 × 8 | 8 × 16 |
| 12 项任务总周期 | 712,077 | 193,356 |
| 按 150 MHz 换算的任务数 / 秒 | 2,527.82 | 9,309.25 |
| 综合面积（mm²） | 0.397244 | 1.043554 |
| 片内局部 SRAM | 24 KiB | 32 KiB |
| 600 个样本中最差层汇总 NRMSE | 0.14181% | 0.14181% |
| SS 工艺角第 0 层平均功率 | 28.503 mW | 91.915 mW |
| SS 工艺角第 0 层单任务能量 | 11.276 μJ | 9.794 μJ |

计时从接受 NICE 指令到最后一笔输出写回应答。两版使用相同的公共 SRAM 端点。v4.3 同时调整了阵列、编解码和 ICB 交接。第 0 层的平均功率上升，执行时间缩短，单任务能量下降约 13.1%。NRMSE 衡量 Dense1 输出矩阵的数值误差。

## 实验二 · 装载器省下了多少写入？

旧装载器每层写满 4 个输入槽和 64 个权重槽。P7 读取槽头长度，跳过填充，保留偏置和原有地址布局。每完成一组权重写入就发布进度，让运算与后续装载重叠。

| 12 层向量 | 写满槽位 | 仅写有效数据与必要头部 | 再加进度通知 | 净降幅 |
|---|---:|---:|---:|---:|
| `worst` | 248,904 | 76,157 | 76,361 | **69.32%** |
| `base` | 248,904 | 85,505 | 85,709 | **65.57%** |

单位为 32 位写入。各列均含每层 6 次邮箱写。中间列按向量推算，最后一列包含每层 17 次进度写，共增加 204 次。该结果衡量装载流量。整机吞吐还需计入固件执行、总线等待、阵列计算与输出写回。

在 `main` 根目录用 Python 3 生成向量，再运行[逐层统计](analysis/loader_traffic.py)。

```bash
python3 -B v4.3/py/scalar_vectors.py
python3 -B analysis/loader_traffic.py
```

## 验证与复现

[P7 测试步骤](https://github.com/zhx-997/server5-10user/tree/codex/kwt-soc-eda#复现) · [测试平台](https://github.com/zhx-997/server5-10user/tree/codex/kwt-soc-eda/soc/p7/tb) · [验收数据](https://github.com/zhx-997/server5-10user/blob/codex/kwt-soc-eda/soc/p7/results/acceptance.json) · [按原始槽头核对流量](https://github.com/zhx-997/server5-10user/blob/codex/kwt-soc-eda/soc/p7/flow/compare_load.py)

| 已验证项目 | 结果 |
|---|---|
| 分组装载与计算 | 行为 SRAM 与 NICE 测试平台，12/12 层通过，槽尾保护字保持原值 |
| 权重就绪与反压 | 1,728 项地址与协议检查通过 |
| ICB 事务 | 2,000 笔完成，另有 2 笔由复位中止 |
| 算术单元 | 16,449 组乘法、64 组点积通过 |

完整 E203 固件驱动下的端到端吞吐、整机综合时序与功耗仍待测量。独立核数据和 P7 仿真各自对应上面的测试配置。

## 版本与资料

[项目导读](02_项目导读/01_从语音到赛题.md) · [材料分工](材料划分.md) · [v2](v2/SERVER_RESULTS.md) · [v3](v3/README.md) · [v3.1](v3.1/README.md) · [v4](v4/README.md) · [v4.1](v4.1/README.md) · [v4.2](v4.2/README.md) · [v4.3](v4.3/README.md) · [原版工作区说明](https://github.com/zhx-997/server5-10user/blob/951ec0301023fbd80ae4a3a800d4b2ceff9a4ba4/README.md)
