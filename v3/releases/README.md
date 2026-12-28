# v3 · 冻结交付清单与实现校验

[v3 总览](../README.md) · [分类包](../packages/README.md) · [实现记录](verification.json)

[五单元调整后的实现](../implementation/qualified200/README.md)对应本目录的验收记录，早期候选数据见 [first_mapping](../results/first_mapping/README.md)。

[verification.json](verification.json) 的 `source_manifest_sha256` 直接记录了 [source_manifest.json](source_manifest.json) 整个文件的 SHA-256。两者共同保存 v3 当时的交付状态。清单含 1,058 项，其中 35 项为打包阶段的 README。核对原始说明时使用提交 `0f30ab1e` 中的 v3 文档，其他源文件及向量仍按原记录核验。

五个分类包和包内成员分别按 [packages/manifest.json](../packages/manifest.json) 校验。服务器验收范围见 [SERVER_RESULTS.md](../SERVER_RESULTS.md)，清单生成与核对流程见 [v3 交付工具](../../03_过程与分析/05_工具/v3正式交付_20261103/README.md)。
