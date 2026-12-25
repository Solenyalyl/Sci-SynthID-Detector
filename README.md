# Sci-SynthID Detector · v12

**科研配图的本地像素筛查与 C2PA 凭证核验**　·　CPU 推理　·　非商业研究

Offline screening for scientific figures with a separate C2PA credential check. This unofficial research tool does not establish the presence or absence of a SynthID watermark.

[快速开始](#快速开始) · [总体性能对比](#总体性能对比) · [结果解读](#结果解读) · [模型与改进](#模型与改进) · [来源与许可](#来源与许可)

这个项目基于 **Jacob Ferrari（[newideas99](https://github.com/newideas99)）** 的 [gpt-image-synthid-detector](https://github.com/newideas99/gpt-image-synthid-detector/tree/5495e09c62dc26112f9a0e6cfab469f9a10f37e3) 开展。v12 是本项目的版本号。我们重新设计了像素特征和分类器，并加入独立的 C2PA 核验。发布包提供推理所需的代码和权重。

> **使用边界**　像素分数反映本地模型的判定，不能当作水印概率、作者身份证明或学术不端证据。C2PA 单独核验文件中的签名及内容绑定。两项结果可能不同。需要确认 OpenAI 信号时，可在获得图片上传授权后使用 [OpenAI 官方验证页](https://openai.com/research/verify/)。

## 总体性能对比

在 **413 张混合参考图** 上，误报从 237 张降至 1 张。在 **12 张有 OpenAI 官方逐图核验记录的图片** 上，v12 判对 10 张，仍有 **1 张误报、1 张漏检**。两组重叠 9 张，不能加总。样本有限，以下数值只描述这些文件上的表现。

| 指标 | 混合参考 · 原版 | 混合参考 · v12 | 官方核验 · 原版 | 官方核验 · v12 |
| :--- | ---: | ---: | ---: | ---: |
| 样本数 | 413 | 413 | 12 | 12 |
| 真阳性 TP | 16 | 21 | 4 | 8 |
| 假阳性 FP | 237 | 1 | 2 | 1 |
| 真阴性 TN | 155 | 391 | 1 | 2 |
| 假阴性 FN | 5 | 0 | 5 | 1 |
| **准确率** | 41.40% | **99.76%** | 41.67% | **83.33%** |
| 真阳性率 TPR / 召回率 | 76.19% | 100.00% | 44.44% | 88.89% |
| 假阳性率 FPR | 60.46% | 0.26% | 66.67% | 33.33% |
| 真阴性率 TNR / 特异度 | 39.54% | 99.74% | 33.33% | 66.67% |
| 假阴性率 FNR | 23.81% | 0.00% | 55.56% | 11.11% |
| 精确率 PPV | 6.32% | 95.45% | 66.67% | 88.89% |
| 阴性预测值 NPV | 96.88% | 100.00% | 16.67% | 66.67% |
| F1 | 11.68% | 97.67% | 53.33% | 88.89% |
| 平衡准确率 | 57.87% | 99.87% | 38.89% | 77.78% |
| 错误数 | 242 | 1 | 7 | 2 |
| 准确率提高 | — | **58.35 个百分点** | — | **41.67 个百分点** |
| 错误数相对减少 | — | **99.59%** | — | **71.43%** |

[下载汇总指标 CSV](metrics.csv)。准确率差值按未舍入的比例计算。错误数相对减少量为（原版错误数 − v12 错误数）÷ 原版错误数。两版均以整图分数严格大于 0.5 为阳性，未将 C2PA 结果计入分类或评分。

### 评测范围与退步案例

- **混合参考组**有 21 个阳性参考和 392 个阴性参考。包括 321 张 Blender 渲染、40 张统计图、2 张同场景科研渲染、27 张 FLUX 来源图、15 张 GPT 来源图和 8 张在组建时已有官方核验记录的图片。来源标签只能作为参考。历次开发中观察过这组表现，不能视为全新盲测。
- **官方核验组**有 9 张官方检出 OpenAI SynthID、3 张官方未检出。除原有 8 张外，还对 4 张重点样本做了定向复核，其中 1 张已在混合组中。样本选择有偏，尤其是阴性仅 3 张。这里的“官方”仅指标签来源，模型和性能评测均由本项目提供。
- **主要改善**集中在渲染图。Blender 组误报由 213/321 降至 0/321，统计图由 8/40 降至 0/40，同场景科研渲染由 2/2 降至 0/2。这些结果不能外推到所有科研图。
- **退步和剩余错误**包括一张官方阳性图从 0.889 降至 0.318，原版判对而 v12 漏检。另有一张官方未检出的 FLUX 来源图在 v12 仍为 0.506。还有一张官方阳性科研图仅为 0.552，接近阈值。

## 快速开始

已验证环境为 Windows x64、Python 3.10 和 CPU。先解压或克隆仓库，在包含 `detect.py` 的目录打开终端。安装依赖需要联网，之后可以离线使用。将下方示例路径换成本机图片路径。

**Windows PowerShell**

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe detect.py "D:\images\figure.png"
```

也可将一张或多张图片拖到 `Check-Sci-v12.cmd`。脚本优先使用本目录的 `.venv`。

**macOS / Linux 参考命令**（需要平台有对应版本的依赖包，未在这些系统实测）

```bash
python3.10 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
.venv/bin/python detect.py "figure.png"
```

激活虚拟环境后，可选择以下命令。

```bash
python detect.py "figure.png" "photo.jpg"
python detect.py --json "figure.png" "photo.jpg" > results.jsonl
python detect.py --screen-only "figure.webp"
python detect.py --c2pa-only "figure.png"
```

支持单帧 PNG、JPEG 和 WebP，单文件上限 160 MiB，保留 Pillow 的大图保护。像素筛查要求短边至少 128 像素，最长边不超过短边的 12 倍。尺寸不满足筛查要求时，仍会尝试核验内嵌凭证。透明图按 RGB 读取。请优先检查原文件，转码、裁切和缩放都可能改变结果。

## 结果解读

默认只向终端输出。使用 `--json` 时每张图片输出一行 JSON，包括文件名和可能来自签名的字段。分享日志前请检查隐私。退出码 0 表示请求的检查已完成，1 表示至少一个文件或组件无法完成检查，2 表示命令参数错误。

- `synthid_screen.score` 是整图分数。`above_threshold` 表示是否严格超过 0.5。0.4 至 0.6 附近、窗口判断有分歧或省略某个窗口后结论翻转时，请查看 `review`。
- `regions` 依次给出从左到右、从上到下的 15 个窗口分数。`columns` 表示每行窗口数。`leave_one_out` 给出逐个省略窗口后的整图分数。局部分数仅用于检查稳定性，不能定位水印。
- `c2pa.state` 反映独立的内嵌凭证检查。`openai_issuer` 仅在凭证可信且主体字段匹配预设 OpenAI 名称时为真。`openai_ai_creation` 还要求创建动作声明算法生成。缺失凭证或名称未匹配时，不能据此排除 AI 生成。

| C2PA 状态 | 含义 |
| --- | --- |
| `trusted` | 签名、文件内容绑定和签发链通过本地核验。时间戳信任另看 `timestamp_trusted` |
| `valid_untrusted` | 签名与内容匹配，但本地列表未确认签发链 |
| `not_found` | 未找到内嵌凭证 |
| `invalid` | 凭证验证失败 |
| `incomplete` | 无法同时确认签名与内容绑定 |
| `unavailable` | 检查未完成，请检查依赖、信任列表或文件 |

核验仅使用随包提供的信任列表快照，关闭远程清单下载和在线 OCSP 查询。证书信任状态可能随时间变化。工具不会上传图片，也不会查询历史样本库。

## 模型与改进

| 环节 | 原项目基线 | 本项目 v12 |
| --- | --- | --- |
| 输入 | 缩放后取中心区域 | 原生像素取 15 个窗口，横图 5×3，竖图 3×5 |
| 分类 | ResNet-18、ResNet-34、EfficientNet-B0 集成 | 单独训练的 RBF 核支持向量机，以残差自相关和频谱为主要依据 |
| 判定解释 | 整图分数 | 整图分数、分区分数和逐窗省略检查 |
| 来源核验 | 本次仅对比像素分类 | 单独报告 C2PA 结果、信任链和内容绑定 |

我们加入了图表、Blender 科研渲染等易误报的阴性对照，并补充逐图核验的阳性样本，以减少视觉风格的干扰。无法证明模型只学习了水印信号。v12 没有沿用原项目的 CNN 权重。

每个窗口边长为 256 像素，短边不足 256 时采用 128 像素。整图先对窗口特征取均值，再归一化和分类。476 维向量分为 60、288、128 三段，核距离权重为 0、1、2，γ 为 0.3。输出分数是分类间隔经 Sigmoid 变换后的显示值。

### 发布内容与数据边界

- [weights.npz](weights.npz) 为冻结的 v12 权重，含归一化参数、61 个支持向量、对偶系数和偏置。每个支持向量是由训练样本得到的数值特征，其中 3 个来自非公开提供的图像。权重保留这些特征，不能视为完全匿名化。
- [detect.py](detect.py)、[screening.py](screening.py) 和 [credentials.py](credentials.py) 提供命令行、模型推理和 C2PA 核验。[test_screen.py](test_screen.py) 使用合成输入，不需要下载数据集。
- 不提供原始图片、数据集清单、逐图哈希库、训练代码或单张检测报告。可以复现本模型的推理流程，无法单靠此仓库重新训练或逐图复算上述评测。部分公开参考样本来自 [bigdatamark/synthid-research](https://huggingface.co/datasets/bigdatamark/synthid-research)。
- [SHA256SUMS](SHA256SUMS) 列出发布文件的完整性摘要。程序会核对权重和两份信任列表，替换文件后需重新审核对应摘要。

## 来源与许可

上游原作者为 **Jacob Ferrari**。基线固定在 [提交 5495e09](https://github.com/newideas99/gpt-image-synthid-detector/tree/5495e09c62dc26112f9a0e6cfab469f9a10f37e3)。v12 的实现、模型与测评由本下游项目负责，未获上游作者、OpenAI 或 Google 官方背书。

> Required Notice: Copyright 2026 Jacob Ferrari (github.com/newideas99)

本项目推理代码和权重按 [PolyForm Noncommercial License 1.0.0](LICENSE) 发布，仅限非商业用途。请保留 [NOTICE](NOTICE) 与许可证。第三方材料遵从各自的授权条款。

C2PA 核验使用单独安装的 [c2pa-python 0.39.2](https://pypi.org/project/c2pa-python/0.39.2/)。随附的两份 PEM 信任列表来自 [Coalition for Content Provenance and Authenticity](https://github.com/c2pa-org/conformance-public/tree/main/trust-list)，以 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 提供，快照内容未修改。
