# v4.1 · base 合成压力组

[原始输入](../../../../v2/vec/README.md) · [同组测量](../../../results/workloads.json) · [v4.2 对照](../../../../v4.2/vec/precision/base/README.md)

本组用于比较合成数据在不同格式下的传输量。12 项任务中，无损差分输出写入 134,530 个字，Block8 输出写入 81,024 个字。

本目录的 layer00 到 layer11 各自有 x/w/b、acc/y、wire/decoded 七个文件，matrix_sat.hex 给出十二层饱和计数。相同组的原始 16 位输入从 v2/vec 读取。每层全部 25,344 个元素参与比对，误差判据与软件浮点评估独立。[格式及上下游](../README.md)
