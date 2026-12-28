# v4.2 · base 合成压力组

[原始输入](../../../../v2/vec/README.md) · [Block8 对照](../../../../v4.1/vec/fast/base/README.md) · [四路对照](../../../../v4.3/vec/streams/base/README.md)

本组 12 项任务在 `tb_kwt_precision` 下合计写入 127,775 个字，用时 1,409,906 个周期。其中第 0 层用时最长，为 124,072 个周期。12 个类别组的最长用时均出现在第 11 层。

合成压力向量，检验不易压缩的数据。 每个输入来源及输出定义见[向量说明](../README.md)。有效 ICB 笔数由 reads.hex / writes.hex 给出，实测周期见[服务器记录](../../../results/workloads.json)。
