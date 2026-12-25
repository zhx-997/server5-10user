# P8.3 开发指南

[项目首页](../README.md) · [赛题边界](requirements.md) · [整机回归](https://github.com/zhx-997/server5-10user/actions/runs/51749500010/job/159978876448) · [综合与网表测试](https://github.com/zhx-997/server5-10user/actions/runs/51749500004/job/159978876563)

[公开工艺复核](../analysis/ppa/README.md)给出时钟、端口预算、宏模型和功耗估算方法。新增的专用乘法器位于 `soc/p8/rtl`，通用实现留在 `v4.3/rtl`。两份源文件定义同名模块，手工编译时按目标选择一份。

## 1. 获取可复现版本

下面的路径从仓库根目录起算。Ubuntu 24.04 的回归使用 Icarus 12.0、Verilator 5.020 和 Yosys 0.33。整机运行使用公开 E203、预编译 RISC-V [固件](../soc/p7/firmware/firmware.hex)与同步行为 SRAM，外部工艺库可留在各自的设计环境。

```bash
sudo apt-get update
sudo apt-get install -y git patch python3 make g++ iverilog verilator yosys
git clone --filter=blob:none --sparse https://github.com/zhx-997/server5-10user.git kwt
cd kwt
git sparse-checkout set soc/p7 soc/p8 v4.3/rtl v4.3/tb v4.3/py v2/vec analysis
python3 analysis/fc1/compare.py analysis/fc1/p83.log
```

最后一条命令比较归档 P8.1 与 P8.3 的 24 项周期，检查层号、两次启动、每层写回数和两版传输量。加上 `--baseline analysis/fc1/p8.log` 可对照 P8。输出应包含 `PASS 24 tasks, 304,128 words`。要验证本地 RTL 修改，继续下一节。

## 2. 跑完整矩阵回归

```bash
set -euo pipefail
git clone https://github.com/riscv-mcu/e203_hbirdv2.git hbird
git -C hbird switch --detach 9f3e34f337f5d0a1236a285871ffa2032491617a
mkdir -p soc/p8/work
(
  cd soc/p8
  iverilog -g2012 -s tb_mul_fc1 -o work/mul tb/tb_mul_fc1.sv rtl/kwt_mul16_pipe.sv
  vvp work/mul
  iverilog -g2012 -s tb_ingress -o work/ingress tb/tb_ingress.sv \
    rtl/kwt_panel_release.sv rtl/kwt_system_ingress.sv
  vvp work/ingress
  iverilog -g2012 -s tb_writer -o work/writer tb/tb_writer.sv rtl/kwt43_writer.sv
  vvp work/writer
)
python3 -B soc/p8/run.py hbird/rtl/e203 --restore-vectors 2>&1 | tee soc/p8/work/fc1.log
python3 analysis/fc1/compare.py soc/p8/work/fc1.log
```

[run.py](../soc/p8/run.py) 在临时构建目录应用[集成补丁](../soc/p8/integration.patch)。它先对共享端口和 ICB 主接口跑独立检查，再用 Verilator 编译含 E203 的整机。[标量模型](../v4.3/py/scalar_vectors.py)核对 952 份原始输入和 1,400 份流数据的冻结清单，整机从中选择 `worst` 和 `base` 两组。

每组从 ROM 启动，执行固件自检。12 项任务后再次启动。每项检查 12,672 个结果字和输出区余下 3,712 个保护字。[监视器](../soc/p8/tb/monitor.svh)在物理 SRAM 端口检查未装载读、重复写、越界、部分字写以及每项的 17 个进度标记。预期每组各打印一次以下记录。

```text
SOC_EXECUTION_ALL_PASS tasks=12 checked_words=152064 boots=2
```

`SOC_MATRIX_PASS.elapsed_cycles` 还包括读回校验，性能统计使用 `P8_TASK.cycles`。起点在装载器发送进度 0 之前，终点为最后一个 NICE 写回应答，两端都计入。系统总周期为各层周期之和。同频吞吐提升按 `旧周期 / 新周期 − 1` 计算。

## 3. 追踪一条 NICE 指令

[main.c](../soc/p7/firmware/main.c) 读取邮箱的新票号，将 8 个 32 位字写到 `0xA0000200`。自定义指令的 opcode 为 `0x7b`、funct7 为 `0x40`、funct3 为 `6`，rs1 传入描述符指针，rs2 为 x0，rd 接收状态。描述符由 [kwt_nice_core](../v4.3/rtl/kwt_nice_core.sv) 校验。

| 描述符偏移 | 数据 |
|---|---|
| +0x00、+0x04 | 固定值 `0x3154574b` 和 `0x00010004` |
| +0x08 | 编码器层号 0–11 |
| +0x0C、+0x10 | X、W 地址 |
| +0x14、+0x18 | b、Y 地址 |
| +0x1C | sx、sw、sy 分别位于最低三个半字节。sy 保留作格式校验，P8 系列按原始 F11 写回 |

| 共享 SRAM 区域 | 起始地址 | 用途 |
|---|---|---|
| 邮箱 | `0xA0000000` | +0 请求票号，+4 完成票号，+8 状态，+0x14 首字回读 |
| 权重进度 | `0xA0000040` | 起始值 `0x4b74b400`，低 5 位记录 0–16 个已提交列组 |
| X | `0xA0001000` | 4 个 4 KiB 槽，头部 9 字 |
| W | `0xA0005000` | 16 组，每组 4 个 1 KiB 槽，头部 2 字 |
| b | `0xA0016000` | 256 个 INT32 |
| Y | `0xA0018000` | 预留 64 KiB，实际写入 50,688 字节，尾地址开区间上界 `0xA0024600` |

输出字地址为 `Y + 512 × row + 32 × group + 4 × pair`，row 取 0–98，group 取 0–15，pair 取 0–7。低半字是偶数列，高半字是相邻奇数列。例：行号 1、组号 2、字对编号 3（均从 0 编号）存放第 38、39 列，地址为 `0xA001824C`。

状态码 0 表示成功，1 表示地址、布局或流格式错误，2 和 3 分别为读、写错误，4 为层号越界。`0x10` 至 `0x13` 依次对应指令编码、描述符地址、格式和读取失败。

## 4. 数据通路与调度

1. [装载器](../soc/p7/tb/panel_load.svh)按有效长度传输 X 和 b，发布任务票号，随后逐组装入 W。每组收到全部写回应答后才提交进度。[进度控制器](../soc/p8/rtl/kwt_panel_release.sv)仅接受连续且成功的标记。
2. [仲裁器](../soc/p8/rtl/kwt_system_ingress.sv)在总线译码前合并两路请求。权重未就绪时先挡住相应读请求，让装载器继续前进。发出后遇到反压则锁定授权，应答始终送回原请求方。
3. [读取器](../soc/p7/rtl/kwt43_reader.sv)轮询 4 条 Rice 码流，X 保留在 8 个条带中。每组 16 个权重列，W 和 Y 分别使用两页。计算第 g 组时，访存端依次读取下一组和写回上一组。组首、组尾分别省去无效传输。
4. [计算阵列](../v4.3/rtl/kwt43_compute.sv)每组分 13 个行块，每块沿 k 轴发出 64 拍。最后一块只提交 3 行。8 个输入和 16 个权重通过行列广播供给 128 个乘加单元。偏置对齐到 F27，40 位累加器按 14、13、13 位分段。末端[舍入到最近偶数并饱和](../v4.3/rtl/kwt_quantize.sv)到 INT16 F11。
5. [写回器](../soc/p8/rtl/kwt43_writer.sv)一行分 8 个字对，首个字对发送时预取下一行。只有在全部结果写回并收到应答后才结束任务。

### P8.2 怎样省掉发命令的一拍

[ICB 主接口](../soc/p8/rtl/kwt43_icb_master.sv)保留一个在途槽。`req` 与 `ret` 对接核内读写器，`cmd` 与 `rsp` 对接 E203。每条通道均在上升沿采样 `valid && ready`。

| 当前状态与握手 | 本拍行为 | 下一状态 |
|---|---|---|
| EMPTY 接到请求 | 直接驱动地址、数据、读写方向。若总线未接收，锁存整笔命令 | 阻塞进入 SEND。已发出则等待响应，同拍收到响应时进入 HOLD_RSP |
| SEND 总线放行 | 发送锁存的命令，暂停期间 payload 保持 | WAIT_RSP 或 HOLD_RSP |
| WAIT_RSP 收到成功应答，消费者就绪 | 同时提交旧事务，并在有新请求时直接发起下一笔 | 新命令握手则留在 WAIT_RSP，被挡则转 SEND，无新请求则回 EMPTY |
| WAIT_RSP 返回时消费者暂停 | 缓存数据与错误位 | HOLD_RSP |
| HOLD_RSP 完成消费 | 交付缓存，成功时可接收下一笔请求，命令经寄存器发出 | SEND 或 EMPTY |
| 错误应答被消费 | 拦截后继请求，向读写器报告错误 | EMPTY |

[定向测试](../soc/p8/tb/tb_icb_forward.sv)模拟可以连续接收命令的从设备。前 64 拍依次接收命令 0–63，第 2 拍起同时返回上一笔结果。返回 63 时总线拉低 `cmd_ready`，主接口接收 64 并保存它。上游切到 65 后再持续阻塞 4 拍，检查输出仍为 64。放行后给 64 注入错误，检查 65 没有发出。整机中还要经过 LSU、BIU、仲裁和同步 SRAM，实际性能由整机日志统计。

这条优化增加了组合路径。接入新总线时要检查返回信号、读写选择和下一命令之间的时序，尤其是延迟响应与新请求同拍的情况。单拍内总线最多返回一笔响应，周转时该响应归旧命令。目标端若用当前命令组合生成响应，应检查闭环并保留寄存隔离。

### 数值细节

[单个 MAC](../v4.3/rtl/kwt43_dot.sv)在乘法器输入处将 X 最低 1 位、W 最低 3 位清零。偏置在第一个有效乘积到达时符号扩展到 40 位，按低、中、高 14 / 13 / 13 位累加。最后一项到达后另行合并进位，下一点积可以开始。图中的 RNE 表示舍入到最近值，中点取偶数。

### P8.3 乘法器接口

每个时钟沿都推进有效位。输入在第 1 个上升沿被接受，第 4 个上升沿后检查 `out_valid`，连续有输入时每拍一个结果。空拍只在对应位置产生气泡，先前的乘积仍继续前进。`out_last` 只随有效乘积传递。异步复位和同步 `clear` 丢弃在途乘积，数据寄存器保留旧值。下游仅在 `out_valid=1` 时消费数据。

[乘法器测试](../soc/p8/tb/tb_mul_fc1.sv)分别固定六个边界值，遍历另一侧对齐后的所有取值，随后插入随机气泡、清空和复位。计数满足发出数等于检查数加丢弃数。若出现 `FC1_ALIGNMENT`，先检查上游的 X 与 W 掩码。若要支持任意 16 位乘积，请改用通用实现并重新综合。

## 5. 复现通用综合与网表检查

```bash
bash analysis/synth_fc1.sh
```

[脚本](../analysis/synth_fc1.sh)输出独立构建目录。Yosys 对专用乘法器、NICE 核、ICB 主接口、共享 SRAM 接口和入口仲裁分别执行层次检查、通用综合与 `check -assert`。NICE 核的 72 个局部 RAM 实例按黑盒保留，包括 8 个 X 存储体、32 个 W 存储体和 32 个 Y 存储体。

| 测试平台 | 综合后检查 |
|---|---|
| [tb_mul_fc1](../soc/p8/tb/tb_mul_fc1.sv) | 331,694 个有效乘积，1,277 项清空或复位丢弃，逐拍检查边界标记 |
| [tb_icb_elastic](../soc/p8/tb/tb_icb_elastic.sv) | 2,000 次完成、2 次复位中断，即时和延迟返回、错误与反压 |
| [tb_icb_turnover](../soc/p7/tb/tb_icb_turnover.sv) | 64 次连续传输，核对地址、数据与返回顺序 |
| [tb_icb_forward](../soc/p8/tb/tb_icb_forward.sv) | 64 拍连续发出、下一笔命令遇阻后保持、错误应答截断 |
| [tb_shared](../soc/p8/tb/tb_shared.sv) | 跨存储体边界、字节掩码、连续交接、7 拍停顿、越界与复位 |
| [tb_ingress](../soc/p8/tb/tb_ingress.sv) | 进度跳号、错误应答、授权冻结、仲裁及回包归属 |

[综合记录摘录](../analysis/fc1/p83-synthesis.log)来自 Yosys 0.33 与 Icarus 通用网表仿真。完整矩阵检查在整机 RTL 上运行。P8.2 对共享 SRAM 的依赖是上升沿同步读、读结果保持、按字节写入。映射目标工艺时重点检查译码器到宏输入、宏输出到返回通路、反压反馈路径。通用逻辑单元计数和 150 MHz 换算吞吐分别用于结构检查和周期比较。

## 6. 修改与排错

| 现象 | 检查位置 |
|---|---|
| `git apply` 报上下文不同 | 核对 E203 固定提交和仓库内的 P7 文件，直接从仓库根运行脚本 |
| `Stale read` 或 `Progress order` | 查看加载应答、门铃和 committed，确认按组发布，起始标记为 0 |
| 第一行正确，后续错列 | 核对 512 字节行距、32 字节列组距和低半字优先顺序 |
| 停顿后多写一笔 | 看 cmd_valid/ready 与 rsp_valid/ready，只在握手成功时递增地址，错误应答禁止接收新请求 |
| 更换编译环境后告警不同 | 对照 P8 和 P8.2 日志。两版 Verilator 均在上游 E203 的 ITCM、DTCM 及 QSPI 报出相同的 UNOPTFLAT 提示 |

P8.3 整机与通用网表的测试提交为 [425f9d5](https://github.com/zhx-997/server5-10user/tree/425f9d5bc16bc59516420ebc49202b0893a5c47b)。[P7 的 UVM 环境](../soc/p7/uvm/README.md)针对寄存式主接口。P8.2 的复位测试以实际总线握手为采样点，随后检查被暂停的应答是否仍被正确保存。

<a id="figures"></a>
## 7. 重绘架构图和性能曲线

在主分支根目录执行以下命令。稀疏检出用户先执行 `git sparse-checkout add tools docs`。图中文字、箭头、阵列单元及折线均保留为矢量对象。

```bash
python3 -m pip install matplotlib
python3 tools/figures.py --proof build/figures
```

[绘图代码](../tools/figures.py)生成[体系结构图](architecture.svg)和[逐层周期图](performance.svg)。前者参考 Chen 等人在 IEEE JSSC 发表的 [Eyeriss 图 2](https://eems.mit.edu/wp-content/uploads/2016/11/eyeriss_jssc_2017.pdf#page=2)的系统、阵列和单元分层表达。图中拓扑、存储组织和数据位宽取自本仓库。后者调用 [compare.py](../analysis/fc1/compare.py)读取三次归档回归，先检查每项完整写回和传输量，再用统一纵轴绘制两个向量集。
