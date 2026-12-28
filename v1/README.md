# v1 · 八路 Dense1 独立核基线

[项目导读](../02_项目导读/README.md) · [技术文档表](../docs/README.md) · [下一版 v2](../v2/README.md) · [两版对照](../v2/REPORT_V1_V2.md)

v1 用一级寄存乘法和顺序调度实现八列并行的第一线性层。每项任务计算一张 99 × 256 输出矩阵。v2 保持数值格式、描述符和外部接口，改用三级乘法流水，并让相邻行的计算与写回重叠。两版共用的输入使逐周期比较有明确的基准。

## 设计、测试与数据

| 查阅内容 | 文件与目录 | 适用范围 |
|:---|:---|:---|
| 数值、地址和错误处理 | [实现规格](implementation_spec.md) · [RTL 模块表](rtl/README.md) | 10 个可综合模块，8 路乘加，15 块局部 SRAM |
| 处理器接口 | [integration/](integration/README.md) · [rtl.f](rtl.f) | E203 包装模块、RV32 驱动、存储宏和时钟模板 |
| 软件参考与输入 | [py/](py/README.md) · [vec/](vec/README.md) | 整数模型、权重、固定向量和两条语音的中间激活 |
| 功能验证 | [tb/](tb/README.md) · [sim.f](sim.f) · [run.sh](run.sh) | 算术、ICB 应答、完整矩阵、错误与复位 |

## 验证记录与修订

[validation.md](validation.md) 与 [server_eda/RESULTS.md](server_eda/RESULTS.md) 保留早期测试条件。[REVISION_FIX1.md](REVISION_FIX1.md) 说明同一 RTL 的时序修复，[fix1 报告](../vm_eda/REPORT.md)将 SMIC40 实现和虚拟机的 GPDK045 点积测试分开列示。2026 年 11 月 2 日的[服务器记录](SERVER_RESULTS.md)对应[本版操作手册](SERVER_GUIDE.md)。

在已配置 XSim 的环境中，从仓库根目录执行单项测试。

```bash
python v1/py/run_xsim.py --tag learn --tops tb_kwt_arithmetic
```

[Xcelium 功能测试](06_xcelium/README.md)和[服务器流程](server_eda/README.md)使用不同的运行环境。[build/](build/README.md) 和 [reports/](reports/README.md) 说明输出位置。

## 发布与历史记录

[原版与 fix1 整包](releases/README.md)按交付阶段区分，[分类包](packages/README.md)按用途区分。查早期打包脚本的输出见 [dist/](dist/README.md)，查修复前的中间资料见 [history/](history/README.md)。
