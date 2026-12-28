# P7 · 蜂鸟 E203 的 NICE 分组装载与压缩写回

[整机版本表](../README.md) · [逐层周期](../../VERIFICATION.md#5-e203-固件驱动的系统仿真) · [组件验证](uvm/README.md) · [验收记录](results/acceptance.json)

P7 在基线 `460e89d` 的 CPU、固件和数值路径上增加了权重组提交控制，并调整 ICB 请求与应答的交接。输入沿用 [v4.3 的四路码流](../../v4.3/vec/streams/README.md)。P7 写回有效压缩字，后续 [P8](../p8/README.md) 改为逐行写回 12,672 个结果字。

| 目录 | 内容与适用范围 |
|:---|:---|
| [firmware/](firmware/main.c) 与 [rtl/](rtl/) | 处理器创建描述符，NICE 接口启动计算，硬件按权重组更新进度 |
| [tb/](tb/tb_soc_boot.sv) 与 [flow/](flow/run_p1_verification.py) | 整机启动、任务装载、结果读回和对照流程 |
| [uvm/](uvm/README.md) | ICB 接口的组件级事务及覆盖率 |
| [results/](results/) | P7 的 RTL 与组件测试日志。[P6 参考值](results/p6_reference.json)记录上一版的时序条件 |

## P7 整机与组件测试

2026 年 12 月 24 日的 [Xcelium 整机仿真](results/xcelium_soc_20261224.log)使用 20.03-s001 版工具、[固件映像](firmware/firmware.hex)、`worst` 输入及行为 SRAM。两次启动均通过，12 层共核对 58,547 个有效输出字。12 项合计 **1,457,604 个周期**，每项平均 121,467 个周期。按目标主频 150 MHz 折算，合计用时 9.717 ms，吞吐量约为 1,235 项/秒。

UVM 组件测试已在同一虚拟机运行 Xcelium 与 UVM 1.2。日志记录 `accepted=200 returned=195 aborted=5 cmd_stalls=72 ret_stalls=646`，`UVM_ERROR : 0`、`UVM_FATAL : 0`，功能覆盖率报告为 96.88%。Xcelium 同时报告 `DPIEXP/IMPDLL`，未生成隐式 `_sv_export.so`；最小 DPI 导出探针也复现该工具诊断。因此该结果作为组件功能与覆盖率证据保留，工具进程退出状态尚不能作为零退出验收依据，见 [UVM 日志](results/xcelium_uvm_20261224.log) 和 [DPI 探针日志](results/xcelium_dpi_probe_20261224.log)。

P7 的[验收记录](results/acceptance.json)将本版综合、静态时序、门级一致性、整机功耗及 600 条样本精度列为未完成。下文 DC 脚本说明的是约束与检查方法。

## 从一次任务看实现

1. 装载器等待上一任务完成，向预留邮箱字 `0xA0000040` 写入 `0x4B74B400` 并等待成功应答。此时所有权重组均关闭。该邮箱字仍使用原 512 KiB SRAM 的普通 ICB 写事务。
2. 将 4 个 X 槽的头和有效数据写至 `0xA0001000` 起始的固定窗口，每槽 9 个头字；将全部 256 个偏置写至 `0xA0016000`。再写描述信息及启动票号。E203 通过 [原固件](firmware/main.c) 创建描述符并执行 NICE，输入已可读取。
3. 装载器同时向 `0xA0005000` 起始的 W 窗口顺序写入 16 组权重，每组跨度 4096 字节，含 4 槽，每槽 2 个头字。每组的有效字全部收到成功写应答后，写入 `0x4B74B400 + n`，其中 n 是从 1 到 16 的累计完成组数。
4. [提交控制器](rtl/kwt_panel_release.sv) 在装载端命令握手时采样标记，成功应答后更新进度。拒绝跳号、错误应答、部分字写和普通数据写对进度的影响。[SoC 顶层](rtl/kwt_e203_soc_top.v) 在原仲裁器前同时限制未就绪权重读的 valid 和 ready。装载器保留继续写入的通路。硬件依赖装载器按序提交，测试台另外检查每个读地址已写入。
5. 加速器在上一组计算期间预取下一组，结果回写至 `0xA0018000`。最后一笔结果写应答到达后方可报告成功。仅成功响应与下一请求可以在 [ICB 主机](rtl/kwt43_icb_master.sv) 同拍交接。

本协议限定于上述地址布局、低半字在前的压缩格式和单笔在途装载端。复位后默认开放全部组以兼容原版串行流程。复位中止或写失败时，放弃当前任务，复位并重新装载，禁止沿用部分结果。启动新任务前须等待旧任务退出。

## 验证与对照

- [组件与矩阵测试](flow/run_local_units.py)覆盖 ICB、进度控制、乘法流水、点积和带装载器的 12 层矩阵。矩阵平台在第一层故意延迟权重，检查反压恢复、读前写、输出位置、数值和槽尾保护字。它由测试平台发指令，使用行为存储模型。
- 完整功能入口 `python3 flow/run_p1_verification.py --paths flow/paths.tcl` 需要设置官方 E203、工艺模型、VCS、向量及历史对照目录。共 16 项，包括四次 ITCM、五个算术与协议检查、流式和串行两次当前 SoC、P5 对照及四种接口场景。每次整机运行须通过两次启动及 12 层、58,547 个有效输出字的核对。
- `python3 flow/compare_load.py --soc performance_comparison.json` 校验逐层事务数，按总周期折算 150 MHz 吞吐。对照使用相同 RTL，串行组填满所有槽并等待装载结束，流式组只写有效字并提前启动。该对照衡量两项装载改动的合计效果。两组均从装载开始计时，至最后一笔结果写应答结束。
- [门级入口](flow/run_p1_sdf.py) 与 RTL 使用[同一装载任务](tb/panel_load.svh)。完整验证需要原始授权环境。使用全新工作目录，避免覆盖旧的仿真或综合记录。

[综合入口](flow/run_p3_dc.py)核对功能日志、实际编译源码和输入校验值。任一项失败即终止。

`verification/`、`work/` 保存本次运行记录。每次完整测试使用独立的工程版本目录，避免覆盖已有证据。`package_manifest.json` 记录交付包文件，迁移目录只调整 `paths.tcl`。

源码或说明修改后，使用 `python3 flow/update_package_manifest.py` 生成交付清单；使用 `--check` 检查清单。清单更新只记录文件内容，不生成任何功能通过标志。`results/source_sha256.json` 还包括交付时的路径配置；可迁移的 `package_manifest.json` 排除 `flow/paths.tcl`，实际测试仍单独核对配置。

## DC 脚本

`flow/dc_synth.tcl` 按设置、约束、综合、报告四部分组织。

1. 设置标准单元、SRAM、RTL、头文件路径和链接库，加载同工艺 Milkyway 与 TLUPlus，然后执行 `analyze`、`elaborate`、`link`。
2. 主时钟 150 MHz，JTAG 10 MHz，常开时钟 32.768 kHz。沿用原接口预算：建立/保持不确定度 0.300/0.100 ns，输入最大/最小延迟 1.000/0.100 ns，输出最大/最小延迟 1.000/−0.100 ns。输入驱动 `INV1_12TH40`，输出负载 0.003396 pF。保留复位与异步输入边界、SRAM 路径分组。
3. 只执行一次 `compile_ultra -no_autoungroup`，按 RTL 中的寄存级综合。
4. 输出 Verilog、DDC、SDC、SDF、SVF，以及面积、建立、保持、电气约束和连接检查报告。

建立使用 SS 0.99 V/−40 ℃、CMAX；保持使用 FF 1.21 V/125 ℃、CMIN，来源为 P6 的全角最差结果。本脚本报告这组最大/最小条件，`PRIMARY_TIMING_PASS` 只标记本组时序结果。

脚本包含工艺模型加载、多时钟和正常报告命令；电路结构与寄存级只在 RTL 中定义。综合流程不执行手工插入缓冲器、替换门或重新连接网表的操作，也不启用 retime 或增量综合。

## 比赛验收

本版功能与综合结果见 `results/acceptance.json`。比赛要求 150 MHz、规定数值精度和新增加速器及接口与内部 SRAM 面积不超过 2.25 mm²。吞吐量包含输入与参数装载、总线等待、CPU 调度和结果写回。整机功耗需要同一网表、同一计时窗口内的活动数据，不能由面积或频率推算。
