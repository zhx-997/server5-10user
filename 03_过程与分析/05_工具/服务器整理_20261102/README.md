# 2026-11-02 · v1 与 v2 分版整理记录

[过程工具索引](../README.md) · [当时的目录说明](server_docs/README.md) · [v1 工程](../../../v1/README.md) · [v2 工程](../../../v2/README.md)

本目录记录两个独立核工程分开维护时的文件迁移、源文件核验和测试汇总。需要实际编译时，使用各版根目录的 Makefile。

| 记录 | 所属阶段 |
|:---|:---|
| `install_server.py` | 按版本分离工程，核对历史包和原目录文件 |
| `prepare_source_sync.py`、`source_sync_manifest.json` | 比较当时的源文件与校验值 |
| `crosscheck_negative_xsim_fixed.py` | 对照 v2 的 58 项异常用例 |
| `finalize_server_delivery.py`、`delivery_verification.json` | 日常命令及交付范围检查 |
| `observed_progress.json` | 阶段性进展，最终状态分别见 [v1](../../../v1/SERVER_RESULTS.md) 和 [v2](../../../v2/SERVER_RESULTS.md) |

当时的 `make check` 覆盖基础功能和双角静态时序。v2 的 SDF 短探针已有记录，全 12 层门级扩展未完成。第 0 层回标对应更早的 [fix1 实验](../../../vm_eda/REPORT.md)。
