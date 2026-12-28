# v4.1 · worst 固定 12 项对照

[v2 选样](../../../../v2/vec/real_speech/worst/README.md) · [本版计时](../../../RESULTS.md) · [v4.2 对照](../../../../v4.2/vec/precision/worst/README.md)

同一批输入在 v4 无损模式下用时 1,568,392 个周期，Block8 模式下用时 1,127,815 个周期。误差另按验证集各层输出统计。

本目录的 layer00 到 layer11 各自有 x/w/b、acc/y、wire/decoded 七个文件，matrix_sat.hex 给出十二层饱和计数。相同组的原始 16 位输入从 v2/vec/real_speech/worst 读取。每层全部 25,344 个元素参与比对，误差判据与软件浮点评估独立。[格式及上下游](../README.md)
