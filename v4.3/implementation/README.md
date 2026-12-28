# v4.3 · 四路码流独立核的工艺实现

[v4.3 总览](../README.md) · [网表与验证关系](rebuilt/README.md) · [面积与时序](../results/ppa.json)

本版映射包括 NICE 核和 72 块局部 SRAM。外接的公共 E203 控制器用于仿真。包含处理器和共享存储器的后续布线结果见 [Stream72 整机](../../physical/stream72/README.md)。

rebuilt 只能由本版通过源码哈希、面积、150 MHz 两工艺角及时序违例检查后安装。映射网表/DDC/SDF 含工艺相关信息，留在服务器；本地/Git 只保留目录说明与 results/ 中的公开身份/数字。修改 RTL 后不能继续引用旧实现的时序。
