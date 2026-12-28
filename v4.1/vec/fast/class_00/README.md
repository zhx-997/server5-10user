# v4.1 · class_00 静音的 Block8 编码

[v4 无损格式](../../../../v4/vec/real_speech/class_00/README.md) · [三种格式的记录](../../../results/workloads.json) · [v4.2 分层定点](../../../../v4.2/vec/precision/class_00/README.md)

本组 12 项任务的无损输出为 75,226 个字，少于 Block8 的固定 81,024 个字。静音样例可以用来观察可变长度输出与固定布局的差别。

本目录的 layer00 到 layer11 各自有 x/w/b、acc/y、wire/decoded 七个文件，matrix_sat.hex 给出十二层饱和计数。相同组的原始 16 位输入从 v2/vec/real_speech/class_00 读取。每层全部 25,344 个元素参与比对，误差判据与软件浮点评估独立。[格式及上下游](../README.md)
