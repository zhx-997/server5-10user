# v4.2 · 标定、验证与行并行度实验

[v4.2 总览](../README.md) · [参数标定](../py/README.md) · [分层参数](../py/profile42.json)

本目录区分生成参数的 `train` 与检查模型误差的 `speech`。复核公开结果时分别查 [training_samples.json](../results/training_samples.json) 与 [accuracy.json](../results/accuracy.json)。

本地 trial_four/trial_three 是同格式三行与四行的 XSim 对照；swap42、immediate42、rice_unit、legacy_final 检查互操作与边界。train、speech、software 分别放训练提取、独立验证和 C/RV32 运行产物。服务器 manual、ppa、gate_sample 保存详细 VCS/DC/PT/SDF 输出。公开结论和摘要放在 [results](../results/README.md)。
