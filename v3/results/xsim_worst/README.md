# v3 · XSim 逐层选样组 worst

[v3 结果目录](../README.md) · [基础组](../xsim_base/README.md) · [输入文件校验](results.json) · [逐层记录](tb_kwt_system.log)

这里保存对 12 层较大误差代表输入的 `tb_kwt_system.log` 和 results.json，结果 29/29。每次完整矩阵核对全部 25,344 个 16 位输出和 40 位累加。与 v2 的周期比较只取最先完成的 12 个不同层任务，排除两次恢复复测。

这组激活可以来自不同样本，类别预测属于原完整模型。[样本映射](../../vec/real_speech/worst/README.md) · [成对周期](../functional.json)
