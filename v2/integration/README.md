# v2 · 与 v1 共用的 NICE 接口

[v2 总览](../README.md) · [v1 端口与描述符全表](../../v1/integration/README.md) · [v2 调度器](../rtl/README.md) · [v3 接口](../../v3/integration/README.md)

v2 改动的是乘法流水和相邻行的调度。本目录的六份接口文件与 v1 对应文件逐字节相同。完整端口表、地址窗口和指令字段见 v1 的接口说明。接入 v2 时仍使用本目录文件与 [v2 的 rtl.f](../rtl.f)。

## 软件与硬件的对应关系

| 文件 | 作用 | 核查内容 |
|:---|:---|:---|
| [e203_subsys_nice_core.v](e203_subsys_nice_core.v) | 连接 E203 与 `kwt_nice_core` | 32 位 NICE 请求、应答和 ICB 访存 |
| [kwt_driver.h](kwt_driver.h) | 构造八字描述符并发出 custom3 指令 | `rs1` 为描述符字节地址，`funct7=0x40`、`funct3=6` |
| [driver_compile_probe.c](driver_compile_probe.c) | 编译驱动调用 | 检查 RV32 指令编码和编译器接口 |
| [check_structure.tcl](check_structure.tcl) · [sram_blackboxes.sv](sram_blackboxes.sv) | 检查层次及宏端口 | 功能仿真改用[行为模型](../tb/kwt_sram_sim.sv) |
| [kwt_clock_template.sdc](kwt_clock_template.sdc) | 提供时钟模板 | 服务器实际约束见 [constraints.tcl](../server_eda/constraints.tcl) |

## 地址与应答

描述符依次存放 `magic=0x3154574b`、`format=0x00010000`、层号、X/W/b/Y 四个字节首址和保留的零字。描述符本身占 32 字节，四个数据区分别占 12,672、32,768、1,024、50,688 字节。一项共需 97,184 字节，各区按 4 字节对齐且互不重叠。

默认 `KWT_MEM_BYTES=0` 时硬件拒绝访存。配置共享窗口后，处理器在发出指令前完成输入与参数的写入，在成功应答后读取 Y。缓存系统还需按平台的一致性要求处理数据可见性。发生错误或复位时，丢弃未完成的输出。

[包装测试](../server_eda/binding.py)核对接口连接，[v1 与 v2 对照](../REPORT_V1_V2.md)比较固定等待下的独立核。真实处理器执行固件的计时记录见 [P7](../../soc/p7/README.md)。
