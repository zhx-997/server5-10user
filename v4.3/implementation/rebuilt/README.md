# v4.3 · rebuilt 网表与独立核功耗

[实现范围](../README.md) · [门级测试](../../results/gate.json) · [功耗摘要](../../results/power_summary.json) · [服务器记录](../../SERVER_RESULTS.md)

当前目录描述用于 v4.3 门级测试和功耗估算的网表。横向比较 v4.2 与 v4.3 时，应同时核对网表版本和存储接口，见[同接口周期记录](../../results/paired_v42.json)。

服务器此处的 synth_kwt_nice_core/ 保存完整加速器映射网表、面积、qualification、死逻辑 ECO 和 Formality 证据。manifest.json 绑定源码与文件哈希。该快照与 build/ppa 的过程目录分开；make timing/门级仿真/功耗都必须验证快照身份。
