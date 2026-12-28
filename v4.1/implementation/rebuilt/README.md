# v4.1 · rebuilt 网表与存储宏

[工艺范围](../README.md) · [三格式 RTL](../../rtl/README.md) · [门级回标](../../results/gate.json)

服务器 synth_kwt_nice_core/mapped.v 是本版完整加速器，含 NICE/ICB、全部三种格式和 41 个 SRAM 宏。qualification.json、area.rpt 和 resize_audit.json 供核验。变更 RTL 后运行 make synth，重新审查单位、频点和合法的单元调整计划。
