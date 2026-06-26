# 在 GPU 機器上建立 CosyVoice 2 環境

> ⚠️ 需要一張 **NVIDIA CUDA GPU**(建議 ≥8GB 顯存)。CPU 無法即時。
> 這個 repo 只放「我們的腳本」;CosyVoice 的模型程式碼從上游 clone。

## 1. 取得 CosyVoice 上游程式碼

```bash
# 在本 repo 旁邊(或任一工作目錄)clone 上游
git clone --recursive https://github.com/FunAudioLLM/CosyVoice.git
cd CosyVoice
git submodule update --init --recursive
```

## 2. 建立 Python 3.10 環境並安裝

```bash
conda create -n cosyvoice -y python=3.10
conda activate cosyvoice

# 先裝對應你 CUDA 版本的 torch(範例為 cu121)
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121

# 安裝 CosyVoice 自己的依賴
pip install -r requirements.txt        # 這是 CosyVoice repo 內的

# 再安裝本 repo 腳本用到的額外依賴
pip install -r /path/to/sound_training/requirements.txt
```

系統依賴(音訊處理需要 sox):

```bash
# Ubuntu/Debian
sudo apt-get install -y sox libsox-dev
# CentOS
# sudo yum install -y sox sox-devel
```

## 3. 讓本 repo 的腳本能 import 到 cosyvoice

兩種方式擇一:

- **A. 把腳本放進 CosyVoice 目錄執行**(最省事):把 `scripts/*.py` 複製到 `CosyVoice/` 下執行。
- **B. 設定 PYTHONPATH**(保持本 repo 獨立):

```bash
export COSYVOICE_ROOT=/path/to/CosyVoice
export PYTHONPATH=$COSYVOICE_ROOT:$COSYVOICE_ROOT/third_party/Matcha-TTS:$PYTHONPATH
```

本 repo 所有腳本都讀 `COSYVOICE_ROOT` 環境變數來定位上游與 `third_party/Matcha-TTS`,
所以建議用 B,先 `export COSYVOICE_ROOT=...` 再跑。

## 4. 下載模型權重

```bash
python scripts/download_models.py            # 預設 ModelScope
# 或: python scripts/download_models.py --source hf
```

完成後權重會在 `pretrained_models/CosyVoice2-0.5B/`。

接著回到 [README.md](../README.md) 的「使用流程」。
