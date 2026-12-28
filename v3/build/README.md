# v3 · 构建目录与 XSim 记录

[v3 总览](../README.md) · [基础向量日志](../results/xsim_base/README.md) · [逐层选样日志](../results/xsim_worst/README.md)

本表说明运行时生成的目录。首次映射的电气检查与最终五单元修复分别见 [first_mapping/](../results/first_mapping/README.md) 和 [qualified200/](../implementation/qualified200/README.md)。

| 路径 | 内容和用途 |
|---|---|
| `manual/compile`、`manual/runs` | 服务器 VCS 编译程序、自检输出、verified.json 和 waves 的 VCD |
| `manual/timing`、`manual/gate` | 所选网表的当前 PT 报告、SDF、可选注释/门级结果 |
| `ppa/<源码指纹>` | 重新综合的原始映射、复位修复、单元替换、逐角记录 |
| `final_base`、`final_worst` | Windows 上最终 RTL 的两个 XSim 运行目录；可阅读的结果已整理进 ../results |
| `base`、`worst` | 首轮候选运行目录，供回溯；最终结果使用带 final 的目录 |
| `transport`、`publish_session` | 本地个人工作区传输和安装过程的临时文件，不参与编译 |

`make clean` 先保存运行记录，再清理服务器的 `build/manual` 目录。原始工具输出保留在运行环境中，公开汇总见 [results/](../results/README.md)。
