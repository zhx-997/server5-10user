# v2 真实语音验证报告（2026-11-02）

[v2 总览](../README.md) · [导出矩阵](../vec/real_speech/README.md) · [逐项日志](logs/README.md) · [后续各版测量](../../analysis/README.md)

本报告对应 v2 独立核。600 条输入的最大逐层汇总 NRMSE 为 **0.03891237%**。其中选出 13 组硬件输入，每组执行 29 项检查，共 **377 项通过**。同样使用 600 条输入的 [v4.3 误差记录](../../v4.3/results/README.md)和 [Stream72 逐样本整机验证](../../analysis/stream72/README.md)采用各自的计算核和输出格式。

| 文件 | 内容 |
|:---|:---|
| [manifest.json](manifest.json) · [report.json](report.json) | 样本选择与浮点、定点输出的逐层误差 |
| [rtl_results.json](rtl_results.json) · [rtl_driver.log](rtl_driver.log) | 按输入组统计的矩阵执行和测试通过数 |
| [predictions.json](predictions.json) | 完整浮点模型的分类结果，与 Dense1 矩阵误差分开统计 |

## 1. 数据来源与样本边界

- 从 [赛题指定上游 README](https://github.com/ARM-software/keyword-transformer/blob/237e4097/README.md) 引用的 Google 地址下载 speech_commands_v0.02 原始包，2,428,923,189 B；只解出 9,981 条验证 WAV，训练和测试音频未解出。
- 原包 SHA-256：`af14739ee7dc311471de98f5f9d2c9191b18aedfe957f4a6ff791c709868ff58`；MD5：`6b74f3901214cb2c2934e98196829835`。本地数据在 `../../datasets/speech_commands_v0.02/`，已由 Git 忽略。
- 固定种子 59185，每类 50 例，共 **600** 个用例：**550 个不同真实 WAV + 50 次同样的全零静音**。其他语音从非目标词中选取，未使用 `_background_noise_` 代替静音。
- 所有候选验证路径同时符合原包 validation_list 和指定源码 which_set，且不在 testing_list。无训练、微调、标定或尺度调整。
- 本轮从验证划分中选择 550 条不同录音，并加入 50 条静音输入。正式评测的样本由组委会另行抽取。

## 2. 实测检查

| 检查 | 结果与覆盖 |
|---|---|
| 模型权重 | 162/162 个已加载张量与 checkpoint 明确语义路径的值逐位相等；包含 Attention、LayerNorm、两层 Dense、投影、token 和分类头 |
| 原处理图对照 | 550/550 个真实 WAV 的 PCM 解码/裁剪/补零，与上游 AudioProcessor 原图逐位相等 |
| 截取位置对照 | 600/600 次原层对象重放 logits 与普通原模型调用逐位相等 |
| 数值验证 | 7200/7200 个样本×层；每层 15,206,400 个输出元素，总共 182,476,800 个 |
| 舍入独立核验 | 数组化 RNE 与原 Fraction oracle 534,290/534,290；全部 156 个导出矩阵再经过原 linear() 全元素核对 |
| 真实输入 RTL | 12 类各一例×12 层 + 每层误差最大的一例，共 13 套；377/377 场景通过 |
| 完整矩阵执行 | 182 次，包括每套的 layer 0/11 重启重复检查；16 位输出和 40 位累加各核对 4,612,608 个元素 |
| 基础组件复测 | 算术 260/260；ICB 4/4；重叠/写错恢复 5/5；乘法边界 524288/524288，含空拍/复位总计 527566 次 |
| 证据完整性 | 30 个受保护 RTL/TB/说明文件未变；550 个 WAV、793 个仿真向量文件 SHA 再核对通过；数值/仿真实际源码与参数 SHA 一致 |

RTL 使用 **Vivado XSim 2023.2** 和既有 tb_kwt_system，保留忙时拒绝、命令/响应背压、错误注入、复位、输出 guard、事务计数和饱和计数检查。TB 中单次矩阵实际写 12672 个 32 位字，总事务 24296。测试台的内存是行为模型，CPU 请求由激励产生。

**600 个用例都做了软件数值验证；没有声称 600×12 个任务全部跑过 RTL。** RTL 导出任务去重后为 **147 个样本×层组合，来源于 14 个真实 WAV 及全零静音**；worst 中部分任务与 class_00 重复。本次 182 次硬件矩阵执行还包含同一输入的复位/恢复复测，不能称为同等数量的不同语音。

## 3. 十二层误差与动态范围

格式保持 X=int16/F11，W=int16/F16，b=int32/F27，acc=int40/F27，Y=int16/F11；64 项精确累加，最后一次最近偶数舍入和饱和。

| 层号（0 起） | 汇总 NRMSE | 最差单样本 NRMSE | 最大绝对 X | 最大绝对浮点 Y | X/Y 饱和数 |
|---|---:|---:|---:|---:|---:|
| 0 | 0.02546287% | 0.02923968% | 5.27029 | 4.90287 | 0 / 0 |
| 1 | 0.02509411% | 0.03435208% | 4.76639 | 4.93897 | 0 / 0 |
| 2 | 0.02877342% | 0.03398730% | 4.64304 | 5.55495 | 0 / 0 |
| 3 | 0.03096492% | 0.04162086% | 5.06062 | 4.29736 | 0 / 0 |
| 4 | 0.03596683% | 0.04615508% | 5.35216 | 4.32366 | 0 / 0 |
| 5 | 0.03589391% | 0.04965161% | 5.28626 | 4.15005 | 0 / 0 |
| 6 | 0.03891237% | 0.05914743% | 5.31982 | 3.90979 | 0 / 0 |
| 7 | 0.03606289% | 0.04256589% | 5.36222 | 4.16826 | 0 / 0 |
| 8 | 0.03620164% | 0.04378335% | 5.14012 | 4.10246 | 0 / 0 |
| 9 | 0.03069129% | 0.03639820% | 5.78142 | 3.88453 | 0 / 0 |
| 10 | 0.02717953% | 0.03240609% | 5.69658 | 4.08629 | 0 / 0 |
| 11 | 0.02163288% | 0.02544291% | 5.62445 | 4.78492 | 0 / 0 |

全部 W/b 编码饱和计数：0/0。最差单个样本×层误差 **0.05914743%**，本轮所有单任务也都 ≤3%。汇总 NRMSE 根据各层误差平方和/参考平方和计算，没有平均样本百分比。

## 4. yes/no 结果意味着什么

原始浮点 KWT 模型在本组均衡输入上分类正确 **589/600（98.17%）**。这是完整模型的分类统计，逐例预测见 [predictions.json](predictions.json)。本版 RTL 的判据为第一线性层输出与定点参考逐位一致。

| 原始浮点模型类别 | 分类正确数 |
|---|---:|
| _silence_ | 50/50 |
| _unknown_ | 48/50 |
| yes | 50/50 |
| no | 48/50 |
| up | 49/50 |
| down | 50/50 |
| left | 50/50 |
| right | 49/50 |
| on | 49/50 |
| off | 49/50 |
| stop | 48/50 |
| go | 49/50 |

本科组本模块的输出是 99 × 256 的 Y 矩阵。GELU、Dense2、其余编码器运算和分类头由后续模型执行。处理器驱动、共享内存交换、整机仿真和综合属于独立的验收环节，见[本科组验证范围](../../02_项目导读/05_本科语音验证到底要做什么.md)。

## 5. 问题记录和仍然缺少的证据

1. 新权重审计初次按 Keras 显示名匹配时，在 dense_5/kernel 名称处停止；日志保留 logs/capture_attempt1_name_audit.log。随后按 checkpoint 的对象语义路径匹配全部 162 个张量，并要求覆盖模型所有权重。第二次在完成样本计算后，报告来源路径的相对/绝对转换报错，记录在 capture_attempt2_report_path.log；修复路径后完整重跑并落盘。没有改权重或降低比较标准。
2. TF2.4.0 / Addons0.12.1 会报告 Dense/GELU 旧对象引用警告。所有带参数对象实际值都已核对；所有样本重放也保持相等。仍保留原始警告。本机采用 TF2.4.0 正式版，非上游当年测试的 rc1 环境；正式评测参考环境需最终复核。
3. v2 的 NICE 请求来自总线功能模型，采用行为 SRAM。处理器执行固件的实验见[后续整机工程](../../soc/README.md)。
4. 本次语音实验检查功能与数值精度。工艺库、时钟约束、门级回标与静态时序记录见 [fix1 报告](../../vm_eda/REPORT.md)。

## 6. 文件与复现

| 路径 | 用途 |
|---|---|
| report.json / manifest.json / predictions.json | 原始数值统计、音频来源与 SHA、逐样本误差/浮点预测 |
| rtl/ | class_00…class_11 和 worst 的实际 DUT 输入/独立 golden |
| rtl_results.json / evidence_verification.json | HDL 汇总和证据再核验 |
| capture.log / rtl_driver.log / logs/ | 原始执行日志、失败审计记录、各次源/向量哈希和生成 TB |
| protected_before.json | 本轮结束再核对的受保护文件哈希 |

从工作区根执行（Python 启动器适用于本机保留的 Windows 环境）：

```powershell
python v2/py/summarize_real_speech.py --capture v2/validation_real_speech_20261102 --snapshot
python v2/py/download_speech_commands.py --out datasets/speech_commands_v0.02
python v2/py/run_model_python.py v2/py/qualify_real_speech.py --data datasets/speech_commands_v0.02 --out v2/validation_real_speech_20261102
python v2/py/run_real_speech_rtl.py --capture v2/validation_real_speech_20261102 --jobs 3
python v2/py/summarize_real_speech.py --capture v2/validation_real_speech_20261102
```

再次运行会更新本目录当次结果；要保存新实验，换一个 --out / --capture 和 RTL --tag。历史发布 ZIP、v1、固定 vec 和 v2 RTL 未修改。
