# v4.2 · 分层定点的交付校验

[v4.2 总览](../README.md) · [分类包](../packages/README.md)

[verification.json](verification.json) 记录 v4.2 最终网表、实测周期及验证范围。[source_manifest.json](source_manifest.json) 登记本版源码、目录说明、向量及五个压缩包的 SHA-256。ZIP 成员的原始校验值另见 [packages/manifest.json](../packages/manifest.json)。

在具备完整向量和工具的 v4.2 目录中，`make acceptance` 核验实测记录，`python3 -B py/delivery.py check` 检查工作目录文件。与下一版对比参考 [v4.3 的公共控制器记录](../../v4.3/results/paired_v42.json)。
