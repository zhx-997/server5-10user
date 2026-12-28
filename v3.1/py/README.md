# v3.1 · 预取实验与同输入周期对照

[v3.1 总览](../README.md) · [v3 基线](../../v3/results/README.md) · [测试台](../tb/README.md) · [逐层结果](../results/functional.json)

[compare.py](compare.py) 将 12 个正常任务的核心周期与 v3 逐层对照。错误恢复时重复执行的任务另作功能检查。

- [run_xsim.py](run_xsim.py) 读取本版 rtl.f、七套测试和 v2 固定输入，调用 Vivado 2023.2。从 v3.1 根目录执行 `python py/run_xsim.py --tag final_base`，程序目录可由 `--bin` 指定。
- [compare.py](compare.py) 核对基线、两种 v3.1 试验的 SHA、实际 PASS 标记、12 层计数及写回数，生成 results/functional.json。试验名称、激励与复现步骤在 [试验记录](../history/README.md)。
- [assets.py](assets.py) 用 vector_manifest.json 从同仓 v2 恢复并核验 952 个固定数据文件。package 生成五个确定性 ZIP，并逐成员复检。命令为 `python py/assets.py vectors` 或 `python py/assets.py package`。
- [delivery.py](delivery.py) 生成本版文件清单并核对交付内容。安装前检查目标目录中的独立修改，校验范围见[发布说明](../releases/README.md)。
