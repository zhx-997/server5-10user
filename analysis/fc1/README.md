# P8 至 P8.3 整机周期与综合记录

[验证目录](../README.md) · [P8.3 源码](../../soc/p8/README.md) · [版本沿革](../../HISTORY.md) · [分模块面积与功耗](../ppa/README.md)

四版都使用 `worst` 和 `base` 两组输入，每组 12 项任务。计时从装载开始，至最后一笔结果写回应答。每项写回 12,672 个 32 位字，两组合计 304,128 个字。

| 版本 | 整机仿真日志 | 24 项总周期数 | 本版对照内容 |
|:---|:---|---:|:---|
| P8 | [p8.log](p8.log) | 5,117,795 | 完整输出与分组装载的基线 |
| P8.1 | [p81.log](p81.log) | 3,586,957 | 共享 SRAM 的同步读返回 |
| P8.2 | [p82.log](p82.log) | 3,181,541 | 总线主接口发令与应答交接 |
| P8.3 | [p83.log](p83.log) | 3,181,541 | 有效位乘法器，保持 P8.2 的读写次数与周期 |

## 复核周期

在仓库根目录执行。第一条比较 P8.1 与 P8.2，第二条以 P8.1 为基线核对 P8.3。

```bash
python3 -B analysis/fc1/compare.py
python3 -B analysis/fc1/compare.py analysis/fc1/p83.log
```

[compare.py](compare.py) 校验每组的两次启动、逐层周期、读写数量和装载进度，并要求被测版总周期减少。P8.2 与 P8.3 的差异需结合[工艺映射报告](../ppa/README.md)判断。

## 综合记录

[synthesis.log](synthesis.log)、[p81-synthesis.log](p81-synthesis.log) 和 [p83-synthesis.log](p83-synthesis.log) 保存通用综合与网表检查信息。生成流程见 [synth_fc1.sh](../synth_fc1.sh)。Nangate45 的工艺映射和乘法器活动实验另存于 [ppa/](../ppa/README.md)。
