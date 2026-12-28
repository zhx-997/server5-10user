# v4.2 · 参数标定、验证集与矩阵任务

[v4.2 总览](../README.md) · [结果解读](../RESULTS.md) · [服务器记录](../SERVER_RESULTS.md)

[training_samples.json](training_samples.json) 记录标定参数所用的训练样本。[accuracy_provenance.json](accuracy_provenance.json) 对应验证集，[accuracy.json](accuracy.json) 汇总每层误差。[workloads.json](workloads.json) 按输入组统计周期。使用公共 E203 SRAM 控制器复测得到的 712,077 个周期另见 [v4.3 的比较记录](../../v4.3/results/paired_v42.json)。

accuracy.json、accuracy_cases.json、accuracy_provenance.json、accuracy_audit.json 给出逐层、逐条、样本及来源校验。training_samples.json 单独列出标定输入。functional.json 是本地 XSim 三行/四行对照，workloads.json 是服务器 VCS 的四种格式逐组原始周期与读写数。ppa.json、gate.json、extra.json 分别记录全核双角 STA、整矩阵 SDF 和定向检查。driver.json、rv32.json 对应 C 比对及指令反汇编。[总报告](../RESULTS.md)
