# FC1 验证记录与复算程序

[仓库首页](../README.md) · [整机源码](../soc/README.md) · [报告与版本](../docs/README.md) · [物理实现](../physical/stream72/README.md)

先按版本选择记录，再按测试对象选择文件。独立计算核、运行固件的 E203 整机和单个乘法器各有计时与功耗范围。

| 实验对象 | 原始记录及说明 | 复核程序 | 结果范围 |
|:---|:---|:---|:---|
| v4.2、v4.3 独立核与 P7 整机 | [验证报告](../VERIFICATION.md) · [P7 摘录](p7_soc_excerpt.txt) | [verify_results.py](verify_results.py) | 独立核从 NICE 握手计时，P7 另含装载和处理器调度 |
| P8 至 P8.3 | [fc1/](fc1/README.md) | [compare.py](fc1/compare.py) | 两套固定输入，各 12 项，均写回完整矩阵 |
| P8.2 与 P8.3 的逻辑实现 | [ppa/](ppa/README.md) | [run.sh](ppa/run.sh) · [check.py](ppa/check.py) | 分模块时序和面积、单个乘法器功耗 |
| GPIO72 | [控制器对照](gpio72/README.md) · [结构与来源](gpio72/ARCHITECTURE.md) | [verify.py](gpio72/verify.py) | 区分 P7 控制器和上游 E203 控制器，比较 GPIO 握手方式 |
| Stream72 | [stream72/](stream72/README.md) | [周期](stream72/verify.py) · [误差](stream72/precision.py) · [阵列](stream72/compare_arrays.py) | RTL、门级、语音验证和整机网表面积，布线后结果单列 |
| MGPR、KWT-Stream-Engine | [refs/](refs/README.md) | [MGPR 整机](refs/mgpr_soc.py) · [KSE 整机](refs/kse_system.sh) | MGPR 每项为一次 FC1，KSE 每项为完整的 12 层编码器 |

## 同名文件的区别

[v4.3/results/accuracy.json](../v4.3/results/accuracy.json) 记录压缩输出经解码后的数值误差。[stream72/accuracy.json](stream72/accuracy.json) 记录完整 F11 写回值相对浮点模型的误差。两份报告都涉及 600 条输入，输出处理方式不同。

[v4.3/results/power_summary.json](../v4.3/results/power_summary.json) 统计第 0 层独立核和局部 SRAM。[ppa/](ppa/README.md) 单列 P8 乘法器与分模块活动。[stream72/power.json](stream72/power.json) 覆盖处理器、互连、加速器和全部存储宏。查找赛时网表的功耗时，使用[参赛材料中的综合对照](../docs/archive/README.md#两次综合的结果)。
