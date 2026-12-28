# v1、v2 与 fix1 冻结交付包

[仓库首页](../README.md) · [v1 与 v2 对比报告](../v2/REPORT_V1_V2.md) · [实现修复与跨工具验证](../vm_eda/REPORT.md)

仓库根目录的 `releases/` 保存 2026 年 11 月 1 日的四个完整工程包。两个子目录都包含 v1 和 v2，目录后缀区分交付阶段。

| 交付阶段 | v1 | v2 | 适用记录 |
|:---|:---|:---|:---|
| [初次冻结](20261101_v2/README.md) | [v1.zip](20261101_v2/v1.zip) | [v2.zip](20261101_v2/v2.zip) | 原始 RTL、测试向量及当时的工具结果 |
| [fix1 实现修复](20261101_fix1/README.md) | [v1_fix1.zip](20261101_fix1/v1_fix1.zip) | [v2_fix1.zip](20261101_fix1/v2_fix1.zip) | 相同 RTL，补充实现修复、虚拟机验证与时序检查 |

## 同名目录的关系

v1、v2 的 `dist/` 是早期打包脚本的输出位置。两版的 `packages/` 说明服务器分类包的生成方式。历史候选与补丁在[归档索引](../99_归档/README.md)中按原路径查询。

从 v3 开始，每版根目录各有一套分类包和校验文件。例如 [v4.3/packages/](../v4.3/packages/README.md) 按用途保存五个 ZIP，[v4.3/releases/](../v4.3/releases/README.md) 保存校验清单。参赛报告、技术文档和演示稿单独存放于 [docs/archive/](../docs/archive/README.md)。
