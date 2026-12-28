# v4.1 · Block8 向量与实验复现

[HISTORY.md](../HISTORY.md) 记录格式选择依据。本页给出从 [v2 原始输入](../../v2/vec/README.md)生成 [Block8 数据](../vec/fast/README.md)的步骤，命令在仓库根目录执行。服务器运行阶段另见 [reports/](../reports/README.md)。

```powershell
python v4.1/py/make_fast_vectors.py
python v2/py/run_model_python.py v4.1/py/qualify_speech.py --data datasets/speech_commands_v0.02 --out v4.1/build/speech --per-class 50
python v4.1/py/run_xsim.py --tag legacy
python v4.1/py/run_xsim.py --tag trial --vectors v4.1/vec/fast/worst --tops tb_kwt_block8
python v4.1/py/run_xsim.py --tag alt --vectors v4.1/vec/fast/worst --define KWT_TEST_SWAP --define KWT_TEST_W1024 --tops tb_kwt_block8
python v4.1/py/run_xsim.py --tag bfpunit --tops tb_kwt_bfp_codec
python v4.1/py/run_xsim.py --tag immediate --vectors v4.1/vec/fast/worst --tops tb_kwt_block8_immediate
python v4.1/py/audit_driver.py --cc gcc
python v4.1/py/local_evidence.py
```
