# v4 · 无损输出版本的发布记录

[v4 总览](../README.md) · [分类包](../packages/README.md) · [两阶段实现](../history/README.md)

本目录的验证记录对应最终实现。第一轮紧凑模式见 [first_candidate.json](../results/first_candidate.json)。工作目录中的说明按源码清单核验，ZIP 内的交付原件按[包内成员清单](../packages/manifest.json)核验。

[source_manifest.json](source_manifest.json) 列出所有公开源、固定输入与分类包的逐文件 SHA，不计自身和私有映射。[verification.json](verification.json) 记录实际功能、门级样本、NICE 计时和冻结网表身份。可在服务器运行 make acceptance 与 python3 py/delivery.py check 复核。
