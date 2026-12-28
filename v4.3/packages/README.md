# v4.3 · 四路码流独立核的分类包

[v4.3 总览](../README.md) · [包内成员校验](manifest.json) · [源码清单](../releases/README.md)

| 文件 | 用途 |
|:---|:---|
| [rtl.zip](rtl.zip) | 15 个可综合文件、说明与 `rtl.f` |
| [tb.zip](tb.zip) | 自检测试和公共 E203 SRAM 控制器依赖 |
| [makefile.zip](makefile.zip) | 构建入口及服务器操作手册 |
| [flow.zip](flow.zip) | 验证脚本、驱动头文件、公开结果和版本说明 |
| [vectors.zip](vectors.zip) | 1,400 个四路向量文件、参数和校验信息 |

压缩包内的说明与成员清单对应原始交付。当前仓库的目录说明另按工作目录校验。P7 和 Stream72 的整机源码见 [soc/](../../soc/README.md)。

manifest.json 为每包及每个成员提供 SHA-256。所有包按固定成员顺序和时间戳生成并回读核对。使用时在同一 v4.3 根目录解压，先读 SERVER_GUIDE.md。服务器可 make package 重建；本地用 python -B v4.3/py/assets.py。它们不包含商业工具、工艺库、映射网表或音频。
