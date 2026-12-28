# v4.3 · 仿真、映射与门级活动的构建目录

[v4.3 总览](../README.md) · [运行命令](../SERVER_GUIDE.md) · [公开结果](../results/README.md)

本地 XSim 的 `public_full` 生成公共 SRAM 控制器仿真记录及 12 层输出，`dot64` 保存点积测试。模型误差见 `speech`，C 与 RV32 编译结果见 `software`。对照 v4.2 时查 [paired_v42.json](../results/paired_v42.json)。

服务器 build/manual 保存日常 VCS 和 STA；ppa 保存综合/修复/等价及扫点；paired 保存同端点 v4.2 参照；power 保存真实宏门级 SDF、VCD 和 PX 报告。生成的工具子目录无需手工逐层阅读。make clean 只清理 manual 并先归档证据，不删除实现或功耗数据。该目录除本说明不提交 Git。
