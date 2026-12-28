# v4.2 · 分层定点与单路残差码流

[v4.2 总览](../README.md) · [14 组向量](precision/README.md) · [参数标定](../py/README.md) · [文件校验清单](../py/precision_manifest.json)

本版在 v4.1 的固定输入上重新计算移位量对应的定点结果。v4.3 复用同一份 [profile42.json](../py/profile42.json)，[四路码流](../../v4.3/vec/streams/README.md)改变了槽位和有效传输字数。核对数值时按层比较解码矩阵。

`precision/` 有 base、class_00…class_11、worst 共 14 组，每组 12 个独立 Dense1 任务。输入源固定在 [v2 向量](../../v2/vec/README.md)，每个 X/W/b 都先校验哈希。base 是合成压力数据；各 class 是真实语音代表输入；worst 是 v2 逐层选择的代表组，并非 v4.2 所有场景里最慢的数据。原始 hex 通过 [vectors.zip](../packages/vectors.zip) 或 `make vectors` 取得。
