# v3 · qualified200 完整核网表

该实现对应[五单元调整](../../history/README.md)后的完整 NICE 核。PrimeTime 从服务器实现目录读取网表，核对 `mapped.v`、`qualification.json`、`resize_audit.json` 和源码校验值。网表与原始测量的 SHA 见 [ppa.json](../../results/ppa.json)，调整前的记录见 [first_mapping](../../results/first_mapping/README.md)。

要复查该实现，在 v3 根执行 `make timing`。要核对比赛频率，执行 `make timing PERIOD=6.666667`。200 MHz 下 SS setup +0.000194 ns、FF hold +0.125206 ns。这个快照的判断范围是完整加速器的前端映射。
