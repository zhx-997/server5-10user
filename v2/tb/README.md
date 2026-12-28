# v2 · 乘法流水、行间重叠与异常测试

[v2 总览](../README.md) · [被测 RTL](../rtl/README.md) · [语音向量](../vec/real_speech/README.md) · [语音验证报告](../validation_real_speech_20261102/README.md)

v2 保留 [v1](../../v1/tb/README.md) 的算术、总线与矩阵测试，并增加[流水边界](tb_kwt_mul_pipeline.sv)、[行间重叠](tb_kwt_overlap.sv)和[异常恢复](tb_kwt_negative.sv)。表中的系统测试由测试台产生 NICE 请求。

| 文件 | 验证内容 | 通过意义 |
|---|---|---|
| tb_kwt_arithmetic.sv | dot64、bias、完整 acc、RNE、饱和、复位、连续任务/背压 | 260/260 算术场景与独立整数 golden |
| tb_kwt_icb.sv | ICB 同拍/延迟应答、命令保持与错误 | 4/4 协议场景 |
| tb_kwt_system.sv | NICE 请求、描述符、全部矩阵、12 层 W/b、范围/格式/复位/读写错误 | 29/29；行为内存与请求激励，不是真 E203 |
| kwt_sram_sim.sv | 本地同步 SRAM 行为模型 | 能做功能仿真，不能替代实际宏时序 |
| tb_foundry_sram.sv | 小规模真实宏接口功能检查 | 需要服务器库/专用入口 |
| tb_kwt_overlap.sv | 行写回与下一行计算重叠、慢总线、错误后重启 | 5/5 v2 调度专项 |
| tb_kwt_mul_pipeline.sv | signed 乘法边界遍历、气泡、复位/clear | 524288 对核心边界样本，另含流水控制检查 |

默认系统输入在 `../vec`；用 `--vectors` 指向新的模型激活目录。`KWT_TEST_SWAP` 测半字交换，`KWT_TEST_W1024` 测 W bank 大宏回退。比较失败先记录首个 layer/row/group/lane/word，禁止改 expected 值来迎合 RTL。

从根运行：`python v2/py/run_xsim.py --tag learn_system --tops tb_kwt_system`。原始日志归档，现有脚本会重建 build。

在[服务器记录](../SERVER_RESULTS.md)中，58 项异常场景与 13 组语音输入的 377 项测试分开统计。
