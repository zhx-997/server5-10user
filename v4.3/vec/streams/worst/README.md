# v4.3 · worst 公共存储接口与整机对照

[逐层样本来源](../../../../v2/vec/real_speech/worst/README.md) · [四路文件格式](../README.md) · [校验清单](../../../py/stream_manifest.json)

同一组的 12 项任务在 [v4.3 独立核](../../../results/extra.json)上使用公共 SRAM 控制器，共用 193,356 个周期。接入 [P7](../../../../VERIFICATION.md#5-e203-固件驱动的系统仿真) 后由 E203 执行固件，从装载开始计时，共用 1,457,604 个周期。两者都核对 58,547 个压缩结果字。

[Stream72](../../../../analysis/stream72/README.md) 复用本组输入和参数，结果按完整矩阵写回，每组 152,064 个字。
