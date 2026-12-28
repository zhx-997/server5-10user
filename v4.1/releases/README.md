# v4.1 · Block8 工作目录与发布校验

[v4.1 总览](../README.md) · [三种格式](../integration/README.md) · [分类包清单](../packages/manifest.json)

本目录记录 v4.1 的源码及实测摘要。分类包包含打包时的说明，工作目录中的 README 使用源码清单的校验值。

[source_manifest.json](source_manifest.json) 固定公开源、运行向量与 ZIP。[verification.json](verification.json) 固定映射、门级样本和功能/吞吐计数。服务器运行 make acceptance 与 python3 py/delivery.py check 可复核。
