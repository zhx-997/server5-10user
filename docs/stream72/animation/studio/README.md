# 一秒语音的识别过程

[仓库首页](../../../../README.md) · [观看完整短片 · 74 秒 · 1080p](../media/keyword.mp4?raw=true) · [分章影片](#分章影片) · [逐周期观察硬件](../README.md#1-处理器发令) · [对照实验](../README.md#同一样本的对照实验)

<a href="../media/keyword.mp4?raw=true">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="../media/keyword.jpg" />
    <img src="../media/keyword.webp" width="100%" alt="短片节选，镜头从麦克风进入封装和局部互连，再回到屏幕上的分类结果">
  </picture>
</a>

短片跟踪 Speech Commands V2 验证集中的第 2 号样本。仪器先显示一秒语音的幅度包络和声学特征，再显示送入第 2 层 FC1 的输入矩阵。镜头进入封装后，先后观察启动位、乘加列和结果写回位。回到仪器时，屏幕从共享 SRAM 的读回值开始，显示主机如何完成后续推理。

## 镜头与数据来源

下表时间对应 [74 秒原片](../media/keyword.mp4?raw=true)。首页循环图从其中 11 个镜头剪出 22 秒。原片内含可选的[简体中文字幕](keyword.zh.vtt)。[播放器](../player.html)的“识别短片”页可逐镜头定位，画面下方列出信号名及对应的仿真记录。

| 起点 | 画面 | 数据或几何依据 |
|:---|:---|:---|
| 00:00 | 语音输入 | 16 kHz 采样，16,000 个采样点。每 50 点取一次绝对值峰值，得到 320 点包络 |
| 00:04 | 声学特征 | 98 × 40 的梅尔频率倒谱系数（MFCC）。加入分类标记并经过前序计算后，FC1 的输入为 99 × 64 |
| 00:08 | 封装开盖 | [封装模型](silicon.py)露出 3.48 mm 见方的裸片。第 2 层的启动字为 `0x052322C2` |
| 00:13 | 键合线 | 沿金线移向裸片边缘。键合线和焊盘的位置由封装示意模型给出 |
| 00:15 | 裸片布局 | [整机](../geometry/kwt_e203_soc_top.tsv)和[加速器](../geometry/fc1_bridge.tsv)两份宏位置表共 345 条记录，右侧加速器边长 1.48 mm |
| 00:19 | 启动信号 | [西侧引脚](../geometry/command.npz)的 `c_data[1]`。移去上层遮挡后，可见第五层金属经两次换层到达第三层金属 |
| 00:22 | 总线切换 | 观察控制桥 `c_ready` 引脚。接收启动字后，外设和系统存储器请求由 DMA 发出 |
| 00:26 | 外设请求 | `p_valid` 指示请求有效，装载器接收 1 个输入包和 16 个参数包 |
| 00:29 | 存储请求 | `m_ready` 对应存储请求通路。首笔读请求在第 10,286 个周期被 SRAM 接收 |
| 00:33 | 四路解码 | 输入存储器从第一批四路写入切换到第二批，再展示最后一批三路有效写入 |
| 00:37 | 双页缓冲 | 第 0 至 2 组的权重和结果页交替使用，预取及写回区间取自 DMA 记录 |
| 00:41 | 乘加阵列 | 16 个乘加列各含 4 个乘加单元。镜头停在[第 0 列](../geometry/column.png)，首个点积舍入后为 40 |
| 00:45 | 结果互连 | [北侧引脚](../geometry/write.npz)的 `m_data[3]`。第一个结果字为 `0x00090028`，该位为 1 |
| 00:48 | 共享 SRAM | 根据[写地址和周期](../trace.npz)依次标出第一次接收结果的存储块，地址范围从 `0xA0018000` 至 `0xA00245FC` |
| 00:51 | 处理器应答 | `c_rsp` 通知 E203 应答有效。处理器读到空闲后，固件通过 GPIOB 通知发送端 |
| 00:54 | 读回与激活 | 首字拆成低、高两个半字。整数 40 还原为 0.01953125，GELU 输出约 0.00991780 |
| 00:58 | 投影与归一化 | 曲线显示第 0 行第 0 列的 256 项累加过程，右侧是残差相加及归一化后的矩阵 |
| 01:02 | 后续编码器 | 先对照第 2 层的四张矩阵，再逐行显示该层至第 11 层的 [64 维分类向量](../recognition.npz) |
| 01:08 | 分类结果 | [分类记录](../recognition.json)中 `runs.one` 的 12 个分数。`yes` 排名第一，Softmax 分数为 90.79% |

**物理几何。** 麦克风、仪器、电路板、封装与键合线是为短片搭建的三维模型。裸片表面的布线图和宏单元位置来自赛后 Nangate45 工程的最终 GDS 和 OpenDB 数据库。六处局部特写按 GDS 多边形及工艺层高重建金属和过孔。金色标出当前观察的导线，存储块的轮廓随仿真中对应的读写操作变化。启动和写回引脚在整机中的位置见[版图细节](../README.md#三维版图)。

**实验范围。** 整机仿真负责第 2 层 FC1。固件通知完成后，测试台读出 SRAM，主机上的 KWT-1 模型完成其余计算。屏幕显示这一次实验的结果。另一次实验将 12 层 FC1 逐层交给整机仿真，结果列在[对照表](../README.md#同一样本的对照实验)中。

## 分章影片

下表的 14 部影片可单独下载，也可用[播放器](../player.html)选择“分章影片”连续观看，全长 3 分 28 秒。每章把三维镜头与本次实验的时序或矩阵计算放在一起。起点按连播时间计算，静态图取自同章的一个观察时刻。

| 起点 | 1080p 影片 | 镜头中的观察点 | 静态图 |
|:---|:---|:---|:---|
| 00:00 | [语音与输入 · 18 秒](../media/stages/00-input.mp4?raw=true) | 语音包络、98 帧特征及第 1 行首项的定点编码 | [输入矩阵](../plates/input.svg) |
| 00:18 | [① 处理器发令 · 18 秒](../media/stages/01-command.mp4?raw=true) | 封装开盖、键合线、启动位 `c_data[1]` | [寄存器写入](../plates/command.svg) |
| 00:36 | [② 总线切换 · 12 秒](../media/stages/02-bridge.mp4?raw=true) | [`c_ready`](../geometry/c_ready.npz) 所在的局部布线及 DMA 接管条件 | [通路选择](../plates/bridge.svg) |
| 00:48 | [③ 分包装载 · 13 秒](../media/stages/03-loader.mp4?raw=true) | [`p_valid`](../geometry/p_valid.npz) 外设请求与首个参数包的就绪时间 | [分组与校验](../plates/loader.svg) |
| 01:01 | [④ 共享存储器应答 · 12 秒](../media/stages/04-sram.mp4?raw=true) | [`m_ready`](../geometry/m_ready.npz) 请求就绪，随后比较读写应答时序 | [存储接口](../plates/sram.svg) |
| 01:13 | [⑤ 四路解码 · 14 秒](../media/stages/05-decode.mp4?raw=true) | 输入存储器第 0 列的第 1、2、25 批写入 | [位游标](../plates/decode.svg) |
| 01:27 | [⑥ 双页缓冲 · 14 秒](../media/stages/06-pages.mp4?raw=true) | 乘加列两端的权重页、结果页和 DMA 传输 | [页切换](../plates/pages.svg) |
| 01:41 | [⑦ 并行点积 · 14 秒](../media/stages/07-array.mp4?raw=true) | 第 0 列和第一个输出的 64 项累加过程 | [部分和](../plates/array.svg) |
| 01:55 | [⑧ 成对写回 · 16 秒](../media/stages/08-writer.mp4?raw=true) | `m_data[3]` 的换层位置及共享 SRAM 第 24 至 36 块 | [写地址](../plates/writer.svg) |
| 02:11 | [⑨ 完成确认 · 11 秒](../media/stages/09-status.mp4?raw=true) | [`c_rsp`](../geometry/c_rsp.npz) 控制应答、忙标志和 GPIOB 通知 | [完成时序](../plates/status.svg) |
| 02:22 | [⑩ 读回与激活 · 12 秒](../media/stages/10-activation.mp4?raw=true) | 在仪器上拆分首字并比较激活前后的 99 × 256 矩阵 | [GELU](../plates/activation.svg) |
| 02:34 | [⑪ 投影与残差 · 14 秒](../media/stages/11-projection.mp4?raw=true) | 256 项乘积、残差支路及层归一化 | [FC2](../plates/projection.svg) |
| 02:48 | [⑫ 关键词输出 · 19 秒](../media/stages/12-recognition.mp4?raw=true) | 后续各层分类向量和仪器上的 12 类分数 | [分类结果](../plates/recognition.svg) |
| 03:07 | [逐层对照 · 21 秒](../media/stages/13-series.mp4?raw=true) | 12 次 FC1 的计时窗口、写入字数及三种计算方式的结果 | [逐层周期](../plates/series.svg) |

**导线的选择。** ②③④⑨分别从控制桥的四个引脚定位，截取 22 µm × 16 µm 窗口。为露出过孔，②③保留第三层及以下的周围金属，④保留第四层及以下，⑨保留第五层及以下。选中的导线保留其换层结构。金色表示位置，握手信号的电平和周期见随后的时序图。

**存储块的选择。** ⑤依次显示第 10,477、10,478、10,557 个周期。最后一批只有三块存储器写入。⑥按仿真中的调度区间标出两对存储页，较亮的轮廓表示 DMA 传输，较暗的金色轮廓表示阵列计算。⑧则按写地址累计标出已经接收结果的存储块。

## 重新渲染

在仓库根目录执行。屏幕图像和视频合成使用 Python 3.11 或更新版本。`FONTS` 指向包含 `NotoSerifSC-VF.ttf`、`times.ttf`、`timesi.ttf`、`timesbd.ttf`、`consola.ttf`、`consolab.ttf` 的目录。渲染使用 Blender 4.5 LTS 自带的 Python 和 Cycles，命令中的 `blender` 指向 Blender 可执行程序。

```bash
set -euo pipefail
film=docs/stream72/animation
studio="$film/studio"
out="$PWD/build/film/studio"
python3 -m pip install -r "$film/requirements.txt"
python3 -B "$film/verify_recognition.py"
python3 -B "$studio/displays.py" "$film" "$FONTS" "$out/screens"
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$studio/shoot.py" -- --dest "$out/frames" --screens "$out/screens" \
  --size 1920 --samples 32 --device OPTIX \
  --shots bench features package bonds die control array write memory tail result
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$studio/shoot.py" -- --dest "$out/details" --screens "$out/screens" \
  --size 1920 --samples 32 --device OPTIX \
  --shots c_ready p_valid m_ready stripes buffers c_rsp readout fc2view
python3 -B "$studio/assemble.py" "$out/frames" "$out/media" --details "$out/details"
python3 -B "$studio/assemble.py" "$out/frames" "$out/media" --preview
```

`--device OPTIX` 使用支持 OptiX 的显卡，CPU 渲染指定 `--device CPU`。可用 `--shots control write` 单独渲染启动和写回引脚。每个镜头从 `0000.png` 开始编号，[合成程序](assemble.py)按[镜头时长](timing.py)检查 19 组镜头共 1,776 帧，输出每秒 24 帧的 `keyword.mp4`。`--preview` 生成循环图和静态封面。在含 `--details` 的合成命令末尾加上 `--master` 可生成较低压缩率的 `keyword-master.mp4`。

### 生成分章影片与静态图

以下命令沿用上节的屏幕、字体和 19 组镜头，另加 12 层串联实验的仪器读数。`--stages` 的编号与影片文件名相同。只生成 15 张矢量图或首尾两张补充动图时，可单独指定 `--plates` 或 `--loops`，无需运行 Blender。

```bash
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$studio/shoot.py" -- --dest "$out/details" --screens "$out/screens" \
  --size 1920 --samples 32 --device OPTIX \
  --shots chainview
python3 -B "$studio/chapters.py" "$FONTS" "$out" --plates --loops \
  --frames "$out/frames" --details "$out/details" \
  --stages 0 1 2 3 4 5 6 7 8 9 10 11 12 13
```

每部影片独立编码，每秒 24 帧。`plates/` 下的矢量图取自与动画相同的绘图指令。系统总图和第 1 至 12 节的黑白动图由[技术动画程序](../README.md#重新生成动画)生成。

### 合并为带章节的单个视频

已有仓库中的 14 部影片时，可直接合并为 4,992 帧的 MP4。以下命令使用 PyAV 19.0.2，保留原视频编码，写入 14 个中文章节名及其起止时间。合并新渲染的影片时，将输入目录换成 `"$out/media/stages"`。

```bash
python3 -m pip install av==19.0.2
python3 -B docs/stream72/animation/studio/edition.py \
  docs/stream72/animation/media/stages build/Stream72-Chapters.mp4
```

### 重新提取引脚窗口

仓库已附[几何文件](../geometry/)。若要从头提取，按[版图几何说明](../README.md#重新提取物理几何)准备 `SOC`、`BRIDGE`、OpenROAD 和 KLayout 0.30.14。先从加速器 ODB 读取引脚中心，再把局部坐标转换到整机坐标，按 GDS 中相邻金属与过孔的实际交叠关系追踪导线。

```bash
export GEOMETRY="$out/geometry"
mkdir -p "$GEOMETRY"
PLACED_ODB="$BRIDGE/6_final.odb" openroad -no_init -no_splash -exit "$studio/pins.tcl"
python3 -B "$studio/windows.py" "$SOC/6_final.gds" "$GEOMETRY" c_ready p_valid m_ready c_rsp
```

| 源文件 | 用途 |
|:---|:---|
| [displays.py](displays.py) | 用仿真读回值和模型中间值绘制仪器屏幕。暖色、冷色分别表示正、负分量，MFCC 按系数先做标准化 |
| [objects.py](objects.py)、[apparatus.py](apparatus.py) | 构造器件、表面材质、测试台和灯光 |
| [silicon.py](silicon.py) | 核对版图版本、宏位置和局部布线，构造封装、裸片及金属截面 |
| [shoot.py](shoot.py) | 配置相机、对焦距离、开盖运动及各镜头的渲染参数 |
| [chapters.py](chapters.py) | 按时间拼接镜头与技术动画，生成静态图、输入与逐层对照动画 |
| [edition.py](edition.py) | 将分章视频合并为可按章节定位的单个视频文件 |
| [pins.tcl](pins.tcl)、[windows.py](windows.py) | 在两级物理设计之间定位接口，提取选定导线的金属和过孔 |
