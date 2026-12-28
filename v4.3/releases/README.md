# v4.3 · 源码、测试结果与分类包的校验关系

[v4.3 总览](../README.md) · [数据与测量](../results/README.md) · [分类包](../packages/README.md)

| 清单 | 核对对象 |
|:---|:---|
| [verification.json](verification.json) | 精度、RTL、工艺映射、门级回标、功耗与软件接口的实验记录 |
| [source_manifest.json](source_manifest.json) | 展开后的 v4.3 源文件、当前目录说明、向量以及五个发布包 |
| [packages/manifest.json](../packages/manifest.json) | 五个冻结 ZIP 的实际成员，包括打包时的说明 |
| [stream_manifest.json](../py/stream_manifest.json) | 四路码流的 1,400 个向量文件 |

准备好完整输入和原始分类包后，在 v4.3 根目录执行 `python3 -B py/delivery.py check` 核查工作目录。重制分类包会把当时的说明文件收入新包，因此包内成员应按各自的发布清单核对。
