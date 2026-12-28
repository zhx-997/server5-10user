# P8 系列整机工程

[整机版本表](../README.md) · [P8.3 开发指南](../../docs/development.md) · [逐层周期](../../analysis/fc1/README.md) · [综合与功耗](../../analysis/ppa/README.md)

本目录保存 P8.3 的集成脚本、替换模块和测试台。P8 至 P8.3 的对照记录集中在 `analysis/fc1/`。四版均通过 E203 的 NICE 接口启动，装载请求从系统译码器上游进入，输出按行完整写回。

## 与 P7、v4.3 的关系

[run.py](run.py) 在临时构建目录汇集上游 E203、[P7 的平台与固件](../p7/README.md)和 [v4.3 的计算模块](../../v4.3/rtl/README.md)，再应用 [integration.patch](integration.patch)。编译时由脚本选择同名模块的具体版本。

| 设计变化 | 本目录中的实现 | 检查方法 |
|:---|:---|:---|
| P8 改为完整矩阵写回 | [写回器](rtl/kwt43_writer.sv)、[入口仲裁](rtl/kwt_system_ingress.sv)、[分组控制](rtl/kwt_panel_release.sv) | [地址和写入顺序](tb/tb_writer.sv) · [入口竞争](tb/tb_ingress.sv) |
| P8.1 缩短共享存储器读返回路径 | [共享 SRAM 控制器](rtl/kwt_shared_sram.sv) | [读写与阻塞测试](tb/tb_shared.sv) |
| P8.2 调整 ICB 请求发出时机 | [总线主接口](rtl/kwt43_icb_master.sv) | [连续请求与错误应答](tb/tb_icb_forward.sv) |
| P8.3 利用操作数低位恒零的条件缩小乘法器 | [四级乘法器](rtl/kwt_mul16_pipe.sv) | [乘法边界测试](tb/tb_mul_fc1.sv) · [单元活动](../../analysis/ppa/lane/) |

P8.2 和 P8.3 的逐层周期相同，乘法器变化反映在面积和开关活动中。P8.3 的整机实验与[赛时 GPIO 方案](../../CONTEST.md)使用不同的装载源。后续 [GPIO72](../gpio72/README.md) 把装载入口移到 GPIO，[Stream72](../stream72/README.md) 进一步改为通过寄存器调度。
