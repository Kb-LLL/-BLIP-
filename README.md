# 明盲助手：基于 BLIP 的图像字幕生成与语音播报视障辅助系统

面向视障人士的图片理解辅助系统。用户上传图片或使用摄像头拍照后，系统自动完成图像字幕生成、中文翻译、关键词提取、语音播报、注意力热力图展示、批量处理和 Excel/音频导出。

本项目同时覆盖课程设计常见评分点：计算机视觉、自然语言处理、语音智能、社会价值场景、模型训练、量化评估、可视化分析、前端交互和工程化交付。

![数据集与字幕分布](docs/assets/data_distribution.png)

## 项目亮点

- **完整 AI 链路**：图片输入 -> BLIP 英文字幕 -> OPUS-MT 中文翻译 -> KeyBERT 关键词 -> Coqui TTS 中文语音 -> Gradio 展示。
- **真实数据训练**：使用 Flickr30k，共 31,783 张图片、158,915 条人工描述，每图 5 条参考字幕。
- **严格数据划分**：按图片划分训练/验证/测试集，避免同一张图片的不同字幕泄漏到不同集合。
- **轻量微调**：BLIP Base 使用 LoRA 微调，只训练 589,824 个参数，占总参数约 0.2627%，适合 8GB 显存。
- **三模型对比**：BLIP Base 原始预训练、BLIP Base + LoRA、BLIP Large 零样本推理均在完整测试集评估。
- **中文可用性**：主界面只展示中文描述、中文关键词和中文语音，英文字幕保留在技术详情和评估数据中。
- **无障碍交互**：Gradio 页面采用大字号、高对比度、明确焦点状态，支持上传、摄像头、批量处理和文件下载。
- **可答辩交付**：包含训练曲线、数据分布、模型对比、课程报告、PPT、验收脚本和轻量提交包构建脚本。

## 运行项目总流程

如果你只想把已经训练好的系统跑起来，直接看 **方式 A**。如果你想从数据处理、训练、评估到启动全部复现，按 **方式 B** 执行。

### 方式 A：项目已经训练好，直接启动使用

适合：本项目当前这种情况，模型、数据、LoRA 权重、评估结果都已经准备好，只需要把系统跑起来使用。

这种方式 **不需要重新训练**，不要执行 `src.training.train`，也不要重新跑完整评估。直接启动 Gradio 即可。

#### 前台启动

```powershell
cd /d D:\hejie
conda activate lxh
.\scripts\run_app.ps1
```

启动成功后打开浏览器：

```text
http://127.0.0.1:7860
```

前台启动时，PowerShell 窗口会一直被 Gradio 占用。需要停止服务时，在这个窗口按 `Ctrl+C`。

#### 后台启动，本项目当前推荐方式

如果希望项目在后台运行，PowerShell 还能继续使用，可以执行：

```powershell
cd /d D:\hejie

New-Item -ItemType Directory -Force -Path outputs\logs | Out-Null

$env:BLIP_SERVER_PORT = "7860"

$process = Start-Process `
  -FilePath "D:\anaconda3\envs\lxh\python.exe" `
  -ArgumentList "app.py" `
  -WorkingDirectory "D:\hejie" `
  -WindowStyle Hidden `
  -RedirectStandardOutput "outputs\logs\gradio_stdout.log" `
  -RedirectStandardError "outputs\logs\gradio_stderr.log" `
  -PassThru

Set-Content outputs\logs\gradio.pid $process.Id
Set-Content outputs\logs\gradio.url "http://127.0.0.1:7860"
```

浏览器访问：

```text
http://127.0.0.1:7860
```

#### 检查项目是否真的跑起来

查看后台进程：

```powershell
$pid = Get-Content outputs\logs\gradio.pid
Get-Process -Id $pid
```

检查网页是否能访问：

```powershell
Invoke-WebRequest -Uri (Get-Content outputs\logs\gradio.url) -UseBasicParsing
```

正常情况下会返回 HTTP `200`。

#### 验证功能是否正常

打开网页后，建议用 `demo_images/128396207.jpg` 测试单图辅助功能。

正常结果应包含：

```text
中文描述：一个穿蓝色衬衫和卡其裤的男人骑着自行车在市街上。
关键词：自行车、街上、蓝色、骑着、衬衫
语音后端：Coqui TTS Baker
模型：Salesforce/blip-image-captioning-base + Flickr30k LoRA
```

如果网页能打开，并且单图识别能输出中文描述、关键词、语音和热力图，就说明项目功能已经正常可用。

#### 停止后台服务

```powershell
$pid = Get-Content outputs\logs\gradio.pid
Stop-Process -Id $pid
```

如果 `conda activate lxh` 没有生效，也可以直接用本机 Conda 环境里的 Python 前台启动：

```powershell
cd /d D:\hejie
D:\anaconda3\envs\lxh\python.exe app.py
```

### 方式 B：从零完整复现

适合：想完整跑一遍课程设计流程，包括数据准备、训练、评估、图表和前端。

先确认数据目录如下：

```text
data/
├── results.csv
└── flickr30k_images/
    ├── 1000092795.jpg
    └── ...
```

完整命令：

```powershell
cd /d D:\hejie
conda activate lxh

# 1. 检查 Python、CUDA、PyTorch 环境
python scripts/verify_environment.py

# 2. 预下载 BLIP、翻译模型、关键词模型、Coqui TTS
python scripts/prefetch_models.py --include-large --include-tts

# 3. 清洗并划分 Flickr30k
python -m src.data.prepare

# 4. 可选：搜索学习率和 LoRA rank
python -m src.training.search

# 5. 正式训练 BLIP Base + LoRA
python -m src.training.train --config configs/train.yaml

# 6. 评估 BLIP Base、LoRA 微调模型、BLIP Large
.\scripts\evaluate_all.ps1

# 7. 生成 README 和报告使用的图表
python scripts/make_readme_assets.py

# 8. 严格验收项目产物
python scripts/project_acceptance.py --strict

# 9. 启动 Gradio 前端
.\scripts\run_app.ps1
```

完整训练在 RTX 4070 Laptop 8GB 上约需数小时，具体时间取决于显卡、磁盘和是否已经缓存模型。只做演示时不需要重新训练。

### 常用运行结果位置

| 目录或文件 | 作用 |
|---|---|
| `outputs/data/` | 清洗后的数据清单和数据统计 |
| `outputs/training/best_adapter/` | 训练得到的最佳 LoRA 权重 |
| `outputs/training/history.csv` | 每轮训练 Loss 和指标 |
| `outputs/evaluation/*_metrics.json` | 三组模型评估指标 |
| `docs/assets/*.png` | README 使用的数据分布、训练曲线、模型对比图 |
| `outputs/runtime/audio/` | 运行时生成的语音文件 |
| `outputs/runtime/exports/` | 批量处理导出的 Excel 和音频 ZIP |

### 本地 Hugging Face 模型离线运行说明

本项目已经改成 **优先使用本地模型，默认离线运行**。也就是说，配置文件里可以继续写：

```yaml
caption:
  model_name: Salesforce/blip-image-captioning-base

translation:
  model_name: Helsinki-NLP/opus-mt-en-zh

keywords:
  model_name: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

代码会自动把这些 Hugging Face 模型名解析到 `D:\hejie\models\huggingface\hub` 里的本地 snapshot，并且加载时使用 `local_files_only=True`，不会在测试功能时反复联网找 Hugging Face。

当前本地模型检查命令：

```powershell
cd /d D:\hejie
conda activate lxh
python scripts/check_local_models.py
```

正常输出类似：

```text
[OK] Salesforce/blip-image-captioning-base
       -> D:\hejie\models\huggingface\hub\models--Salesforce--blip-image-captioning-base\snapshots\...
[OK] Salesforce/blip-image-captioning-large
       -> D:\hejie\models\huggingface\hub\models--Salesforce--blip-image-captioning-large\snapshots\...
[OK] Helsinki-NLP/opus-mt-en-zh
       -> D:\hejie\models\huggingface\hub\models--Helsinki-NLP--opus-mt-en-zh\snapshots\...
[OK] sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
       -> D:\hejie\models\huggingface\hub\models--sentence-transformers--paraphrase-multilingual-MiniLM-L12-v2\snapshots\...
```

相关代码位置：

| 文件 | 作用 |
|---|---|
| `src/common.py` | `resolve_local_model_path` 负责把 Hugging Face 模型名解析成本地路径 |
| `src/models/blip_lora.py` | BLIP Base / Large 使用本地路径和 `local_files_only=True` 加载 |
| `src/services/translator.py` | OPUS-MT 翻译模型使用本地路径加载 |
| `src/services/keywords.py` | 多语言 MiniLM 关键词模型使用本地路径加载 |
| `scripts/check_local_models.py` | 一键检查本地模型是否存在 |

如果你手动下载模型，也可以放到下面任意一种位置，项目会自动识别：

```text
D:\hejie\models\blip-image-captioning-base
D:\hejie\models\Salesforce--blip-image-captioning-base
D:\hejie\models\huggingface\hub\models--Salesforce--blip-image-captioning-base\snapshots\具体版本号
```

推荐下载命令：

```powershell
conda activate lxh
$env:HF_ENDPOINT="https://hf-mirror.com"
huggingface-cli download Salesforce/blip-image-captioning-base --local-dir D:\hejie\models\blip-image-captioning-base
```

已经下载好的情况下，不需要删除缓存，也不需要重新下载。先运行 `python scripts/check_local_models.py`，只要显示 `[OK]`，项目就会直接读本地模型。

### Windows 本地连接断开问题

如果浏览器或终端出现类似错误：

```text
ConnectionResetError: [WinError 10054] 远程主机强迫关闭了一个现有的连接
/gradio_api/startup-events failed (code 502)
```

通常不是 BLIP 模型坏了，而是 Windows 本地 `127.0.0.1` 连接被代理/VPN/浏览器插件干扰，或者 Gradio 在 Windows 下和默认 Proactor 事件循环有兼容问题。

项目启动入口 [app.py](app.py) 已做处理：

- Windows 下切换为 `asyncio.WindowsSelectorEventLoopPolicy()`。
- 自动设置 `NO_PROXY=127.0.0.1,localhost,::1`。
- 默认清理 `HTTP_PROXY`、`HTTPS_PROXY`、`ALL_PROXY` 等代理环境变量。
- 设置 `GRADIO_ANALYTICS_ENABLED=False`。
- Gradio 启动时使用 `strict_cors=False`、`share=False`、`server_name=127.0.0.1`。

如果你确实需要保留代理变量，可以在启动前设置：

```powershell
$env:BLIP_KEEP_PROXY="1"
python app.py
```

一般本地演示不建议保留代理。

### MySQL 落库说明

本项目已支持把识别输出写入 MySQL。当前配置在 [configs/app.yaml](configs/app.yaml)：

```yaml
database:
  enabled: true
  host: 127.0.0.1
  port: 3307
  user: root
  password: "1234"
  database: blip_vision_assistant
  charset: utf8mb4
  connect_timeout: 5
```

启动项目前先确认 MySQL 服务已启动，然后执行：

```powershell
cd /d D:\hejie
conda activate lxh
python scripts/check_mysql.py
```

正常输出类似：

```text
MySQL OK: 127.0.0.1:3307/blip_vision_assistant, caption_results=1, batch_exports=0
```

程序会自动创建数据库和数据表：

| 表名 | 作用 |
|---|---|
| `caption_results` | 保存单图和批量中每张图片的完整识别输出 |
| `batch_exports` | 保存批量处理导出的 Excel/ZIP 文件记录 |

`caption_results` 保存字段包括：

```text
id, source, filename, caption_en, caption_zh,
keywords_json, keywords_text, audio_path, heatmap_path,
model_name, generation_time, sequence_score, error, created_at
```

查询最近 10 条识别结果：

```sql
USE blip_vision_assistant;

SELECT
  id,
  source,
  filename,
  caption_zh,
  keywords_text,
  audio_path,
  heatmap_path,
  created_at
FROM caption_results
ORDER BY id DESC
LIMIT 10;
```

Gradio 页面里单图识别成功后，运行信息会显示：

```text
MySQL记录ID：1
```

批量处理结果表格中也会显示每张图片对应的 `MySQL ID` 和 `MySQL状态`。

## 系统架构

```mermaid
flowchart LR
    A[用户上传图片/摄像头拍照] --> B[图像读取与 RGB 预处理]
    B --> C[BLIP Image Captioning]
    C --> D[英文 Caption]
    D --> E[OPUS-MT 英译中]
    E --> F[中文图像描述]
    F --> G[KeyBERT + Jieba 关键词]
    F --> H[Coqui Baker TTS]
    C --> I[ViT Patch Attention 热力图]
    F --> J[Gradio 单图展示]
    G --> J
    H --> J
    I --> J
    J --> K[Excel / MP3 ZIP 导出]
```

实际工程入口位于 [app.py](app.py)，Gradio 页面由 [src/ui/app.py](src/ui/app.py) 构建，核心推理编排在 [src/services/pipeline.py](src/services/pipeline.py)。

## 功能演示

单图辅助页提供图片上传和摄像头入口，输出中文描述、关键词、自动播放语音和模型关注区域热力图。

批量处理页支持最多 100 张图片，自动生成每张图的中文描述、关键词和语音文件，并导出：

- Excel：图片名、中文描述、关键词、模型、耗时、音频文件、生成时间。
- ZIP：每张图片对应的 MP3/WAV 语音文件。

实验分析页展示：

- Flickr30k 数据划分与字幕长度分布。
- Train/Validation Loss、Token Accuracy、BLEU、ROUGE、CIDEr 曲线。
- BLIP Base、LoRA 微调模型、BLIP Large 的指标和推理成本对比。

## 项目目录

```text
configs/                 训练、评估和应用配置
data/                    Flickr30k 原始数据，本地使用，不建议提交到 GitHub
demo_images/             演示图片
docs/                    课程报告、答辩材料、README 图表资源
docs/assets/             GitHub README 使用的分析图
models/                  HuggingFace / Coqui 模型缓存，本地使用，不提交
outputs/                 数据清洗、训练、评估、运行时导出结果，不提交
scripts/                 环境、下载、训练、评估、验收、材料生成脚本
src/data/                Flickr30k 清洗、修复、划分和 Dataset
src/models/              BLIP 加载、LoRA 注入、参数统计
src/training/            LoRA 训练和超参数搜索
src/evaluation/          BLEU、ROUGE、METEOR、CIDEr 和可视化
src/services/            字幕、翻译、关键词、TTS、热力图、导出
src/ui/                  Gradio 前端
tests/                   自动化测试
app.py                   Gradio 启动入口
```

## 技术栈

| 模块 | 技术 | 落地文件 | 作用 |
|---|---|---|---|
| 图像字幕 | BLIP Base / Large | [src/services/captioner.py](src/services/captioner.py), [src/models/blip_lora.py](src/models/blip_lora.py) | 从图片生成英文描述 |
| 轻量训练 | PEFT LoRA | [src/training/train.py](src/training/train.py) | 低显存微调 BLIP Base |
| 中文翻译 | Helsinki-NLP OPUS-MT | [src/services/translator.py](src/services/translator.py) | 英文 Caption 转中文，并转为简体 |
| 关键词 | KeyBERT + multilingual MiniLM + Jieba | [src/services/keywords.py](src/services/keywords.py) | 从中文描述提取 3 到 5 个关键词 |
| 语音合成 | Coqui TTS Baker / Windows SAPI 回退 | [src/services/tts.py](src/services/tts.py), [scripts/coqui_tts_worker.py](scripts/coqui_tts_worker.py) | 生成中文 WAV/MP3 |
| 可视化 | Matplotlib + ViT attention | [src/evaluation/visualize.py](src/evaluation/visualize.py), [src/services/heatmap.py](src/services/heatmap.py) | 训练曲线、模型对比、注意力热力图 |
| 前端 | Gradio | [src/ui/app.py](src/ui/app.py) | 单图、摄像头、批量、实验分析 |
| 导出 | Pandas / openpyxl / zipfile | [src/services/export.py](src/services/export.py) | Excel 与音频 ZIP |

## 核心推理流程如何落地

统一结果结构定义在 [src/services/types.py](src/services/types.py)：

```python
CaptionResult(
    filename,
    caption_en,
    caption_zh,
    keywords,
    audio_path,
    model_name,
    generation_time,
    sequence_score,
)
```

`sequence_score` 只作为生成可信度参考，不把它当成分类准确率。

核心流程在 [src/services/pipeline.py](src/services/pipeline.py)：

```python
caption_en, score, elapsed = self.captioner.generate(loaded)
caption_zh = self.translator.translate(caption_en)
keywords = self.keywords.extract(caption_zh)
audio_path = self.tts.synthesize(caption_zh)
heatmap_path = create_attention_heatmap(...)
```

这样每个技术点都有清晰边界：

- BLIP 只负责视觉理解和英文图像字幕。
- OPUS-MT 负责把英文字幕转成中文。
- KeyBERT 只在中文文本上抽取关键词。
- Coqui TTS 只接收中文文本并生成语音。
- Gradio 只负责交互展示和文件下载。

## 数据集与预处理

本项目使用 Flickr30k：

| 项目 | 数量 |
|---|---:|
| 图片 | 31,783 |
| 人工描述 | 158,915 |
| 每图描述数 | 5 |
| 训练集图片 | 25,426 |
| 验证集图片 | 3,178 |
| 测试集图片 | 3,179 |

数据目录要求：

```text
data/
├── results.csv
└── flickr30k_images/
    ├── 1000092795.jpg
    └── ...
```

运行数据准备：

```powershell
conda activate lxh
python -m src.data.prepare
```

数据准备脚本 [src/data/prepare.py](src/data/prepare.py) 会完成：

- 修复 `2199200615.jpg` 标注行缺失分隔符的问题。
- 检查每张图是否有 5 条描述。
- 检查图片文件是否存在、是否损坏。
- 按图片名划分训练/验证/测试，避免字幕泄漏。
- 生成 `outputs/data/train.csv`、`val.csv`、`test.csv` 和 `data_summary.json`。

训练时的数据增强在 [src/data/dataset.py](src/data/dataset.py)：

- 随机裁剪。
- 水平翻转。
- 轻度亮度、对比度、色彩扰动。
- 文本只清理空格和异常标点，不做过度改写。
- 每轮为每张图片轮换一条人工描述，5 轮覆盖 5 条参考描述。

## 环境安装

推荐环境：

- Windows 10/11
- Conda 环境：`lxh`
- Python `>=3.10,<3.13`
- NVIDIA GPU，8GB 显存可运行本方案
- 当前实测环境：RTX 4070 Laptop 8GB

安装流程：

```powershell
conda activate lxh
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup_cuda.ps1
pip install -r requirements.txt
```

如果希望复现实测环境版本，可参考：

```powershell
pip install -r requirements-lock.txt
```

验证环境：

```powershell
python scripts/verify_environment.py
```

预下载模型，避免答辩现场临时联网：

```powershell
python scripts/prefetch_models.py --include-large --include-tts
```

本项目脚本默认优先使用 Conda `lxh` 环境；如果 PowerShell 中 `conda activate` 不生效，也可以直接使用：

```powershell
D:\anaconda3\envs\lxh\python.exe app.py
```

## 启动教程

### 前台启动

前台启动最适合调试和答辩前检查，日志会直接显示在 PowerShell 里。

```powershell
cd /d D:\hejie
conda activate lxh
.\scripts\run_app.ps1
```

启动成功后访问：

```text
http://127.0.0.1:7860
```

停止服务：在运行 Gradio 的 PowerShell 窗口按 `Ctrl+C`。

### 直接用 Python 启动

如果 PowerShell 脚本不能执行，可直接运行：

```powershell
cd /d D:\hejie
conda activate lxh
python app.py
```

或者指定本机环境：

```powershell
cd /d D:\hejie
D:\anaconda3\envs\lxh\python.exe app.py
```

### 修改端口

默认端口是 `7860`。如果端口被占用，可以改成 `7861`：

```powershell
cd /d D:\hejie
conda activate lxh
$env:BLIP_SERVER_PORT=7861
python app.py
```

访问：

```text
http://127.0.0.1:7861
```

### 后台启动

如果希望启动后继续使用当前 PowerShell，可以使用后台方式：

```powershell
cd /d D:\hejie
$env:BLIP_SERVER_PORT=7860
Start-Process -FilePath "D:\anaconda3\envs\lxh\python.exe" `
  -ArgumentList "app.py" `
  -WorkingDirectory "D:\hejie" `
  -WindowStyle Hidden
```

查看端口是否启动：

```powershell
Get-NetTCPConnection -LocalPort 7860 -State Listen
```

停止后台服务时，先找到占用端口的进程：

```powershell
$pid = (Get-NetTCPConnection -LocalPort 7860 -State Listen).OwningProcess
Stop-Process -Id $pid
```

首次启动会加载 BLIP、OPUS-MT、KeyBERT 和 TTS，速度会比后续启动慢。答辩前建议先运行一次单图识别，确认模型缓存和语音合成都正常。

## 训练参数

正式训练配置在 [configs/train.yaml](configs/train.yaml)。

| 参数 | 当前值 | 说明 |
|---|---:|---|
| BLIP 模型 | `Salesforce/blip-image-captioning-base` | 微调 Base，Large 只做推理对比 |
| 图像处理 | `BlipProcessor` 默认预处理 | 使用 BLIP/CLIP 标准尺寸与归一化 |
| 最大文本长度 | 40 | Caption 最大 token 长度 |
| Beam Search | 4 | 推理生成候选束宽 |
| LoRA rank | 8 | 低秩适配器维度 |
| LoRA alpha | 16 | LoRA 缩放系数 |
| LoRA dropout | 0.05 | 防止过拟合 |
| 冻结视觉编码器 | true | 降低显存和训练成本 |
| Epoch | 10 | 最多训练 10 轮 |
| Batch size | 4 | 8GB 显存下实际 batch |
| 梯度累积 | 4 | 有效 batch size = 16 |
| 学习率 | `1e-4` | 搜索后采用 |
| Weight decay | 0.01 | AdamW 权重衰减 |
| Warmup ratio | 0.05 | 余弦学习率预热 |
| 混合精度 | fp16 | CUDA 下启用 |
| Early stopping patience | 2 | 当前监控 `val_loss` |
| 生成式验证样本 | 256 | 每轮计算 BLEU/ROUGE/CIDEr |

参数搜索脚本在 [src/training/search.py](src/training/search.py)，搜索范围：

```text
learning_rate: 2e-5, 5e-5, 1e-4
LoRA rank:     8, 16
```

运行搜索：

```powershell
python -m src.training.search
```

正式训练：

```powershell
.\scripts\train_full.ps1
```

或直接运行：

```powershell
python -m src.training.train --config configs/train.yaml
```

断点续训：

```powershell
python -m src.training.train --config configs/train.yaml --resume-from outputs/training/last_adapter
```

训练输出：

| 文件 | 说明 |
|---|---|
| `outputs/training/best_adapter/` | 验证损失最低的 LoRA 权重 |
| `outputs/training/last_adapter/` | 最后一轮 LoRA 权重 |
| `outputs/training/trainer_state.pt` | 优化器、调度器、AMP、历史记录 |
| `outputs/training/history.csv` | Loss、Token Accuracy、BLEU、ROUGE、CIDEr |
| `outputs/training/parameter_stats.json` | 总参数量与可训练参数量 |
| `outputs/training/training_summary.json` | 最优 epoch 与训练摘要 |

当前训练摘要：

| 指标 | 数值 |
|---|---:|
| 总参数量 | 224,561,468 |
| 可训练参数量 | 589,824 |
| 可训练比例 | 0.2627% |
| 完成 epoch | 10 |
| 最优验证 Loss | 2.6713 |
| 最优验证 Loss epoch | 10 |
| 最终 BLEU-4 | 0.2222 |
| 最终 ROUGE-L | 0.4552 |
| 最终 CIDEr | 0.5770 |

![训练曲线](docs/assets/training_curves.png)

训练曲线可以看出，验证 Loss 从 `2.7819` 持续下降到 `2.6713`，说明 LoRA 适配器确实学习到了 Flickr30k 的描述风格。CIDEr 在早期已经达到较高水平，后续验证 Loss 继续下降但 CIDEr 有波动，说明 Caption 任务不能只看单一损失函数，答辩时应同时展示 BLEU、ROUGE、METEOR 和 CIDEr。

## 模型评估与指标输出

评估代码位于 [src/evaluation/evaluate.py](src/evaluation/evaluate.py)，指标实现位于 [src/evaluation/metrics.py](src/evaluation/metrics.py)。

快速冒烟评估：

```powershell
python -m src.evaluation.evaluate --preset base --max-samples 20 --batch-size 4
```

完整三模型评估：

```powershell
.\scripts\evaluate_all.ps1
```

也可以单独评估：

```powershell
python -m src.evaluation.evaluate --preset base --batch-size 4
python -m src.evaluation.evaluate --preset finetuned --batch-size 4
python -m src.evaluation.evaluate --preset large --batch-size 1
```

评估输出位置：

```text
outputs/evaluation/
├── base_metrics.json
├── base_predictions.csv
├── finetuned_metrics.json
├── finetuned_predictions.csv
├── large_metrics.json
└── large_predictions.csv
```

指标含义：

| 指标 | 关注点 | 解释 |
|---|---|---|
| BLEU-1 | 单词命中 | 生成文本与参考描述的一元词重合 |
| BLEU-2/3/4 | 短语匹配 | 越高阶越强调连续短语一致性 |
| ROUGE-1/2/L | 召回与最长公共子序列 | 衡量生成内容覆盖参考描述的程度 |
| METEOR | 精确率、召回率与片段惩罚 | 对词序和覆盖度更综合 |
| CIDEr | TF-IDF n-gram 语义一致性 | 图像字幕领域常用，更关注区分性描述 |
| 平均推理时间 | 工程效率 | 每张图片生成 Caption 的平均耗时 |
| 峰值显存 | 部署成本 | CUDA 推理时的峰值显存占用 |

完整测试集结果，每张测试图使用 5 条人工描述作为参考：

| 模型 | 测试图片 | BLEU-1 | BLEU-2 | BLEU-3 | BLEU-4 | ROUGE-L | METEOR | CIDEr | 平均推理时间 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BLIP Base | 3,179 | 0.6262 | 0.4731 | 0.3475 | 0.2494 | 0.4526 | 0.3564 | 0.5417 | 0.062s |
| BLIP Base + LoRA | 3,179 | 0.5567 | 0.4154 | 0.3038 | 0.2207 | 0.4541 | 0.5057 | 0.5374 | 0.214s |
| BLIP Large | 3,179 | 0.6303 | 0.4455 | 0.3053 | 0.2099 | 0.4413 | 0.4466 | 0.6355 | 0.254s |

![模型对比](docs/assets/model_comparison.png)

### 评估分析

1. **BLIP Base 的 BLEU-4 最高**  
   Base 原始预训练模型在短语级匹配上表现最好，说明 BLIP 在通用图像字幕任务上已有较强能力。

2. **LoRA 微调提升了 ROUGE-L 和 METEOR**  
   LoRA 模型的 ROUGE-L 从 `0.4526` 提升到 `0.4541`，METEOR 从 `0.3564` 提升到 `0.5057`。这说明微调后生成文本在内容覆盖和单词召回上更贴近 Flickr30k 标注，但 BLEU-4 和 CIDEr 没有超过 Base，可能与训练轮数、选取 `val_loss` 保存最佳权重、以及 LoRA 只训练 query/value 有关。

3. **BLIP Large 的 CIDEr 最高**  
   Large 模型 CIDEr 达到 `0.6355`，说明更大模型生成的区分性描述更强。但它的推理耗时和参数量也更高，因此本项目只将 Large 作为零样本评估对比，不在 8GB 显存下做完整微调。

4. **工程取舍**  
   如果目标是实时辅助，Base 推理最快；如果目标是展示训练能力和课程完整性，Base + LoRA 更适合；如果目标是强调语义描述质量，Large 的 CIDEr 更有优势。

生成 README 图表：

```powershell
python scripts/make_readme_assets.py
```

该脚本会从 `outputs/data/`、`outputs/training/` 和 `outputs/evaluation/` 读取真实实验结果，生成：

```text
docs/assets/data_distribution.png
docs/assets/training_curves.png
docs/assets/model_comparison.png
```

## Gradio 前端

前端入口：

```powershell
python app.py
```

页面结构：

| 页面 | 功能 |
|---|---|
| 单图辅助 | 上传/摄像头、中文描述、关键词、语音播放、热力图 |
| 批量处理 | 多图上传、进度显示、结果表格、Excel 下载、音频 ZIP 下载 |
| 实验分析 | 数据分布、训练曲线、模型对比 |

无障碍设计在 [src/ui/app.py](src/ui/app.py) 的 `CSS` 中落地：

- 字号提升到 18px。
- 高对比度背景和按钮颜色。
- `focus-visible` 明确键盘焦点。
- 避免复杂装饰，优先清晰操作。

## 语音合成策略

语音模块在 [src/services/tts.py](src/services/tts.py)：

1. 优先使用 `tts_models/zh-CN/baker/tacotron2-DDC-GST`。
2. Coqui 在独立 worker 进程 [scripts/coqui_tts_worker.py](scripts/coqui_tts_worker.py) 中运行，避免 TTS 依赖影响主进程。
3. 使用 `imageio-ffmpeg` 将 WAV 转为 MP3。
4. 如果 Coqui 加载失败，Windows 下尝试 Microsoft Huihui / Chinese SAPI 离线语音。
5. 如果语音失败，系统仍返回中文描述和关键词，保证答辩演示不中断。

验证中文语音：

```powershell
python scripts/verify_tts.py --synthesize --text-file configs/tts_test_text.txt
```

## 批量导出

批量处理由 [src/services/pipeline.py](src/services/pipeline.py) 的 `process_batch` 调用 [src/services/export.py](src/services/export.py) 完成。

Excel 包含两个工作表：

- `识别结果`：面向用户的中文结果。
- `技术详情`：英文 Caption、中文 Caption、生成分数、热力图路径等。

导出字段：

| 字段 | 说明 |
|---|---|
| 图片名 | 原始文件名 |
| 中文描述 | 翻译后的中文 Caption |
| 关键词 | 3 到 5 个中文关键词 |
| 模型 | 当前使用模型与 LoRA 状态 |
| 处理耗时 | Caption 生成耗时 |
| 可信度参考 | 生成序列分数，仅作参考 |
| 音频文件 | MP3/WAV 文件名 |
| 生成时间 | 结果生成时间 |
| 错误 | 单张图片失败时的错误信息 |

## 测试与验收

运行单元测试：

```powershell
pytest
```

运行项目验收：

```powershell
python scripts/project_acceptance.py
```

严格验收：

```powershell
python scripts/project_acceptance.py --strict
```

严格验收会检查：

- Flickr30k 数据规模和划分。
- 图片级划分是否无泄漏。
- LoRA 权重是否存在。
- 训练历史是否完整。
- Base、LoRA、Large 是否完成完整测试集评估。
- BLIP、OPUS-MT、MiniLM、Coqui、pkuseg 是否可离线加载。
- 中文语音、图表、Word、PPT、演示图片和提交包是否存在。

## 一键生成课程材料

生成 Word 报告和 PPT：

```powershell
python scripts/build_course_materials.py
```

生成轻量提交包：

```powershell
python scripts/build_submission.py --group 08组
```

需要同时包含完整预测 CSV：

```powershell
python scripts/build_submission.py --group 08组 --include-predictions
```

提交包会排除 `data/`、`models/` 和大体积缓存，只保留代码、配置、报告、PPT、LoRA adapter、评估 JSON、图表和演示图片。

## 社会价值与落地场景

本项目不是替代导盲杖、导盲犬或专业无障碍设备，而是作为图片信息理解辅助工具，适合以下场景：

- 视障用户理解手机相册、网页图片、社交媒体图片。
- 家属或志愿者批量为图片生成无障碍文字说明。
- 教育场景中辅助理解课堂图片、教材插图、实验照片。
- 内容平台为图片生成中文替代文本和语音描述。
- 课程答辩中展示 CV + NLP + Speech 的完整多模态应用。

## 常见问题

**1. CUDA 不可用怎么办？**

先确认当前 Python 来自 `lxh` 环境：

```powershell
where python
python scripts/verify_environment.py
```

如果不是 `D:\anaconda3\envs\lxh\python.exe`，请重新 `conda activate lxh`。

**2. 显存不足怎么办？**

把 [configs/train.yaml](configs/train.yaml) 中 `batch_size` 调为 2，并把 `gradient_accumulation_steps` 调为 8，有效 batch size 仍保持 16。

**3. BLIP Large 为什么不微调？**

BLIP Large 参数量更高，在 8GB 显存上完整微调风险大。本项目将 Large 作为 FP16 零样本推理对比，保证方案可运行、可复现。

**4. Coqui 首次加载很慢怎么办？**

答辩前运行：

```powershell
python scripts/prefetch_models.py --include-tts
python scripts/verify_tts.py --synthesize --text-file configs/tts_test_text.txt
```

**5. GitHub 上图片不显示怎么办？**

运行：

```powershell
python scripts/make_readme_assets.py
```

确认 `docs/assets/` 下存在三张 PNG，并且它们没有被 `.gitignore` 排除。

## 技术依据

- BLIP Base：<https://huggingface.co/Salesforce/blip-image-captioning-base>
- BLIP Large：<https://huggingface.co/Salesforce/blip-image-captioning-large>
- OPUS-MT en-zh：<https://huggingface.co/Helsinki-NLP/opus-mt-en-zh>
- KeyBERT：<https://maartengr.github.io/KeyBERT/>
- Coqui TTS：<https://pypi.org/project/coqui-tts/>

## 评分项对照

| 评分点 | 本项目对应内容 |
|---|---|
| 计算机视觉 | BLIP ViT 图像编码、注意力热力图 |
| 自然语言处理 | Caption 生成、英文到中文翻译、关键词提取 |
| 语音智能 | Coqui TTS 中文语音播报与 MP3 导出 |
| 数据集 | Flickr30k 标准图像字幕数据集 |
| 模型训练 | BLIP Base LoRA 微调、超参数搜索、断点续训 |
| 评价指标 | BLEU-1 到 BLEU-4、ROUGE-1/2/L、METEOR、CIDEr |
| 模型比较 | Base、LoRA、Large 三组完整测试集结果 |
| 可视化 | 数据分布、训练曲线、模型对比、注意力热力图 |
| 前端展示 | Gradio 单图、摄像头、批量、实验分析 |
| 工程交付 | README、测试、验收脚本、报告、PPT、提交包 |
