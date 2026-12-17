# MemeSorter · 表情分拣站

用本地视觉模型自动整理表情包。支持静态图片和动图、六种表情分类、可调置信度和 CSV 明细。安装完成后可断网使用。

## Windows 快速开始

准备好 Git、Git LFS 和 64 位 Python 3.10，在 PowerShell 中执行以下命令。

```powershell
git clone https://github.com/litsum/MemeSorter.git
Set-Location MemeSorter
git lfs install --local
git lfs pull
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

以后可双击 **表情分拣站.exe**。启动器会调用同目录的 `.venv`，请保留完整项目目录。遇到启动问题可双击 `start.bat` 查看报错。

模型文件 `models/siglip2.pt` 约 186 MB，由 Git LFS 管理。如果文件只有几百字节，请在克隆目录运行 `git lfs pull`。仓库附带已生成的示例特征、标签和校准参数，不含原始表情包。首次启动时预览区为空，直接选择自己的图片文件夹即可。

## 使用

1. 选择、拖入文件夹或粘贴路径。默认包含子目录，跳过以点开头的子目录和程序以前生成的结果目录。
2. 选择保存位置。留空时会在输入目录下新建 `分类结果_年月日_时分秒`，同名文件自动编号。请确保有空间存放整批图片的副本。
3. 默认要求第一名置信度至少 **30%**，并且领先第二名至少 **5 个百分点**。两项均可在界面调到 0。点击「开始分类」，程序先整理整批尺寸，再分析图片。原文件保持不变。
4. 点击分类筛选图片，点击卡片查看第一候选和判定原因。「打开结果」可查看输出目录及 `分类明细.csv`。运行中停止会保留已分类的文件，清除本次临时副本。

| 目录 | 含义 |
| --- | --- |
| angry | 生气 |
| confused | 疑惑 |
| cute | 可爱 |
| happy | 开心 |
| sad | 难过 |
| shy | 害羞 |
| normal | 待确认。未通过筛选的图片都保存在这里 |

支持 JPG、PNG、GIF、WebP、BMP 和单页 TIFF，按文件内容判断实际格式。宽、高均不超过 512 像素，保持比例，小图不会放大。符合尺寸且无需旋转的文件直接复制。动图最多抽取 5 帧用于识别，输出保留动画，重编码可能合并连续相同画面。需要缩放且缩放后总像素超过 9600 万的动图会跳过，损坏或无法处理的文件会在明细中列为 `error`。

## 如何判断入选

[Google SigLIP 2 Base](https://huggingface.co/google/siglip2-base-patch16-224) 在本地提取图像特征。程序结合中英文表情描述、示例图相似度及在示例上拟合的分类器打分。CUDA 可用时优先使用显卡，无法使用时自动切换到 CPU。日常运行只读取 `models` 中的权重与特征，图片和路径不会上传。

模型只有六个可入选的类别。`normal` 示例用于校准拒绝分数，六类训练目标均为 0。第一候选分数低于阈值、前两名分差不足、并列第一或与所有示例的最高余弦相似度低于 0.65 时，图片进入 `normal`。卡片上的百分比始终是第一候选的分数。

如果第一名是 32%，第二名是 25%，相差 7 个百分点，默认设置会收录这张图。想让 20% 左右的第一候选也入选，可以把阈值调到 20%，最小分差调到 0。并列第一和相似度过低的图片仍归入 `normal`。想恢复旧版标准，可设为 85% 和 15 个百分点。修改后重新分类会生成新目录，之前的结果保持不变。

### 本地验证结果

对工作目录的 291 张图做 5 次分层五折验证，每轮从示例索引和校准数据中排除待测图。下表固定最小分差为 5 个百分点，统计 1,455 次重复预测，原始 `normal` 的 58 张图共参与 290 次预测。入选率按全部预测计算。

| 阈值 | 入选次数 | 入选率 | 入选中分对的比例 | normal 被误收次数 |
| --- | ---: | ---: | ---: | ---: |
| 20% | 1,237 | 85.0% | 47.2% | 215 |
| 25% | 1,177 | 80.9% | 48.6% | 189 |
| **30%** | **1,050** | **72.2%** | **50.9%** | **153** |
| 35% | 906 | 62.3% | 53.3% | 127 |
| 40% | 748 | 51.4% | 56.1% | 99 |
| 50% | 523 | 35.9% | 58.1% | 73 |
| 75% | 159 | 10.9% | 81.8% | 2 |
| 85% | 89 | 6.1% | 91.0% | 0 |

默认设置适合先粗分再复查。正确入选从旧版的 81 次增加到 534 次，同时误分也增多，尤其要复查「可爱」里的害羞或待确认图片。同一批示例参与了方案选择，这些指标仅供参考。直接用完整索引分类示例库会出现不同结果。

## 维护和命令行

如需使用显卡，请选择适合显卡驱动的 PyTorch 版本。Windows 启动器的源代码为 `launcher.cs`。

```powershell
.\.venv\Scripts\python.exe app.py
.\.venv\Scripts\python.exe pipeline.py "D:\表情" --output "D:\整理" --threshold 30 --min-gap 5
.\.venv\Scripts\python.exe -m unittest -v
```

`--top-only` 可以关闭子目录扫描，`--device cpu` 可强制使用 CPU。

### 更新示例

要用自己的样本替换内置索引，请先在 `memes` 下建立上表中的七个子目录，每个目录至少放入 5 张人工确认的图片。重建会覆盖 `models/examples.npz`。只需评估内置索引时，跳过 `build_index.py` 即可。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_index.py
.\.venv\Scripts\python.exe calibrate.py
```

### 重新导出模型（可选）

日常运行和更新示例不需要这一步。`models/siglip2.pt` 是从 Google 发布的 SigLIP 2 Base Patch16 224 提取的半精度 TorchScript 视觉编码器，输出池化表示及第七层的空间平均特征。`models/prompts.npz` 存放六组中英文提示词向量。原模型采用 Apache 2.0 许可，见 `models/LICENSE.txt`。

若需重建，请在项目根目录创建 `.build`，从[模型文件页](https://huggingface.co/google/siglip2-base-patch16-224/tree/main) 将 `model.safetensors`、`config.json`、`tokenizer.json`、`tokenizer_config.json`、`special_tokens_map.json` 下载到该目录。安装构建依赖后运行 `export_model.py`，再运行 `build_index.py`。导出脚本会检查[官方权重 SHA-256](https://huggingface.co/google/siglip2-base-patch16-224/blob/main/model.safetensors)。
