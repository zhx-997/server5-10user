# KWT-1 FC1 accelerator · E203 NICE

面向关键词识别模型 KWT-1 的数字 IC 项目。E203 执行固件，发出一条 NICE 自定义指令，硬件计算 **Y = XW + b** 并将 99 × 256 个结果写回 512 KiB 共享 SRAM。一次任务包含 1,622,016 次乘加。12 次任务分别使用 12 层的参数。

[当前 SoC 工程](soc/p7/README.md) · [硬件源码](soc/p7/rtl) · [验证入口](soc/p7/flow) · [验收记录](soc/p7/results/acceptance.json) · [赛题原文](01_核心参考/赛题介绍.pdf)

## 本分支做了什么

从 [P7 NICE 开发版](https://github.com/zhx-997/server5-10user/tree/460e89d840d60449ee1f28c37dd4fb82d1ddd026) 继续开发。保留 8 × 16 乘加阵列、定点格式、四路 Rice 编码、双缓冲和 E203 固件。变化集中在数据进入阵列前的等待时间。

- **按有效长度装载。** 原装载器每层写满 4 个输入槽和 64 个权重槽。新装载器读取每槽长度，传输头部与有效载荷，保留槽地址和全部偏置。
- **装载与运算重叠。** 输入和偏置写完即可启动 E203。加载器接着按 16 列一组写权重。每组写应答收齐后，加载器通过同一个 32 位端口发布进度。仲裁前拦住尚未提交的权重读，给加载器留出端口。
- **减少 ICB 空拍。** 成功响应被取走的同一拍可锁存下一条命令。总线维持单笔在途，错误响应和反压期间暂停交接。

### 冻结向量上的装载流量

| 12 层输入集 | 原装载写入（32 位字） | 新装载写入（32 位字） | 降幅 | 有效输出字 |
|---|---:|---:|---:|---:|
| `worst` · P7 默认 | 248,904 | 76,361 | 69.32% | 58,547 |
| `base` · 高熵输入 | 248,904 | 85,709 | 65.57% | 128,364 |

按冻结的压缩向量统计。两列都计入每层 6 次邮箱写，新方案另计 17 次进度写。输出另列。该统计只反映装载器写入量。实际吞吐须计入 E203 调度、仲裁、计算和最终写回应答。

## 验证结果

[GitHub Actions 回归记录](https://github.com/zhx-997/server5-10user/actions/runs/51489162084) · [测试配置与范围](soc/p7/results/acceptance.json)

| 检查 | 结果 |
|---|---|
| 分组装载与 FC1 联合仿真 | `worst` 组 12/12 层通过，58,547 个有效输出字与参考值逐位一致，槽尾保护字保持原值 |
| 权重就绪与反压 | 1,728 项地址及协议检查通过。矩阵测试含人为延迟，观察到 881 拍权重读等待，随后正常完成 |
| ICB | 2,000 笔完成，另有 2 笔复位中止。连续即时响应测试中，64 笔事务共 129 拍 |
| 算术与向量 | 16,449 组乘法、64 组点积通过，校验了 1,400 份向量文件 |

## 复现

使用 Linux、Python 3、Icarus Verilog 12、Verilator 5、Make 和 C++ 编译器，在仓库根目录运行。原始向量按字节校验，请保留 Git 中的换行格式。

```sh
python3 -B soc/p7/flow/update_package_manifest.py --check
for suite in icb panel multiply dot; do
  python3 -B soc/p7/flow/run_local_units.py --suite "$suite" || exit 1
done
python3 -B v4.3/py/scalar_vectors.py
python3 -B soc/p7/flow/compare_load.py
python3 -B soc/p7/flow/run_local_units.py --suite matrix --verilator --vectors v4.3/vec/streams/worst
```

[代码回归](.github/workflows/kwt-panel.yml)使用行为 SRAM 和测试平台发出的 NICE 指令。完整 SoC 验证还要由真实 E203 执行固件。配置和串行对照见 [P7 说明](soc/p7/README.md)。本分支目标为 150 MHz、计分面积 ≤ 2.25 mm²、最差层 NRMSE ≤ 3%。整机时序、面积、功耗和官方精度仍需同一配置的实测。

## 版本索引

| 入口 | 内容 |
|---|---|
| [项目导读](02_项目导读/01_从语音到赛题.md) · [材料划分](材料划分.md) | 赛题背景、输入输出和资料来源 |
| [v2](v2/SERVER_RESULTS.md) · [v3](v3/README.md) · [v3.1](v3.1/README.md) | 早期功能、乘法流水线和权重预取 |
| [v4](v4/README.md) · [v4.1](v4.1/README.md) · [v4.2](v4.2/README.md) | 输出压缩、数值表示和误差验证 |
| [v4.3](v4.3/README.md) · [编码与软件接口](v4.3/integration/README.md) | 独立核、参考模型和测试向量。独立核性能单列 |
| [SoC / P7](soc/p7) · [固件](soc/p7/firmware) · [测试平台](soc/p7/tb) | 本分支的 E203 接入、分组装载、时序流程和回归测试 |
| [历史首页](https://github.com/zhx-997/server5-10user/blob/460e89d840d60449ee1f28c37dd4fb82d1ddd026/README.md) | 早期版本的详细归档与原始操作说明 |

## 设计参考

[XR097 / KWT Stream Engine](https://github.com/XR097/KWT-Stream-Engine/blob/HEAD/docs/arch/kse-microarch.md) 用单口 SRAM、进度门铃和预取重叠 12 层编码器的装载与计算。本设计按 FC1 的四路压缩槽和 16 列权重组发布进度，沿用 NICE。两者每次任务的工作量不同。

[gugugugg / kwt-e203-ffn](https://github.com/gugugugg/kwt-e203-ffn) 同样执行 FC1，使用 64 路 MAC 和私有 SRAM 门控。这里借鉴其在相同输入与计时范围下对照各版本的做法。代码和测量结果分别归各项目所有。
