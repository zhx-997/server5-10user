# v4.1 · Block8 测试数据

[v4.1 总览](../README.md) · [软件模型](../py/README.md) · [传输格式](../integration/README.md) · [逐组测试](../results/workloads.json)

[fast/](fast/README.md) 收录 14 组 Block8 输入和参考值的说明，每组 85 个数据文件。原始 INT16 和无损差分路径沿用 [v2 原始矩阵](../../v2/vec/README.md)。后续 [v4.2](../../v4.2/vec/README.md) 采用新的分层参数与残差编码。

在仓库根目录运行 `python3 -B v4.1/py/scalar_vectors.py` 可生成并核对 1,190 个向量。预生成数据在 [vectors.zip](../packages/vectors.zip) 中，逐文件校验值见 [fast_manifest.json](../py/fast_manifest.json)。
