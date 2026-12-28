# v3.1 · rebuilt 网表与时序复核

[映射范围](../README.md) · [本版约束](../../server_eda/constraints.tcl) · [各频点结果](../../results/ppa.json)

服务器下级 synth_kwt_nice_core/ 包含 mapped.v、mapped.ddc、area.rpt、qualification.json、resize_audit.json。根 manifest.json 与快照内容一起核对。改动 RTL 后执行 make synth，通过后再 make timing。重新安装时保留上一个快照作追溯。公开仓库仅保存说明和可公开的数值摘要。[服务器操作](../../SERVER_GUIDE.md)
