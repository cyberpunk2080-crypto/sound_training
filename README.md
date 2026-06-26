# Realtime 中文 TTS — 克隆特定人聲(CosyVoice 2)

即時、低延遲、可克隆指定說話人、**完全本地 / 開源**的中文語音合成。
核心模型採 **[CosyVoice 2 (0.5B)](https://github.com/FunAudioLLM/CosyVoice)**(Apache-2.0)。

## 為什麼是 CosyVoice 2(而不是 OpenVoice)

需求是「即時 + 克隆特定人聲 + 本地開源 + 中文」。在這個交集裡 CosyVoice 2 目前最佳:

| 模型 | 首包延遲 | 串流 | 中文 | 克隆 | 備註 |
|------|---------|------|------|------|------|
| **CosyVoice 2 (0.5B)** | **<150ms**(可近 100ms) | ✅ chunk-aware,近無損 | ◎ | ◎ zero-shot | **本專案採用**,Apache-2.0 |
| OpenVoice V2 | 快 | 一般 | ○ | 音色轉換 | 你已測過的基準 |
| GPT-SoVITS | 中 | 一般 | ◎ 相似度頂級 | ◎ few-shot | 退路:相似度需求高時 |
| F5-TTS | 低(RTF≈0.15) | 陽春 | ○ | ◎ | 退路:速度/品質均衡 |

> **zero-shot 克隆只需一段 3–10 秒參考音檔,通常不必先訓練。**
> 若相似度不夠,再用數小時單人錄音做 SFT 微調(延遲不變)。

## ⚠️ 硬體前提

CosyVoice 2 需要 **NVIDIA CUDA GPU**(建議 ≥8GB 顯存)。**CPU 無法即時。**
本 repo 只放腳本與設定;請在你自己的 GPU 主機 / 雲端 GPU 上執行。

## 使用流程

### 0. 環境(一次性)
依 [`scripts/setup.md`](scripts/setup.md):clone CosyVoice 上游、建 py3.10 conda 環境、安裝、
`export COSYVOICE_ROOT=/path/to/CosyVoice`。

### 1. 下載模型權重
```bash
python scripts/download_models.py            # ModelScope(CN 最快)
# python scripts/download_models.py --source hf   # HuggingFace
```

### 2. 準備參考音檔(目標說話人)
```bash
python scripts/prepare_reference.py 你的錄音.m4a -o data/ref/spk.wav --max-sec 10
```
輸出 16k 單聲道乾淨片段。**記下這段音檔的逐字稿**,下一步要用。

### 3. 離線克隆 — 先確認「像不像」
```bash
python scripts/tts_zero_shot.py \
  --ref data/ref/spk.wav \
  --prompt-text "參考音檔裡實際說的話" \
  --text "你好，這是用克隆音色合成的第一句測試。" \
  --out output/zs
```
試聽 `output/zs_0.wav`。像目標人 → 進下一步;不夠像 → 換更乾淨/更長參考音檔,或做 SFT 微調。

### 4. 串流合成 — 量測即時延遲(核心)
```bash
python scripts/tts_stream.py \
  --ref data/ref/spk.wav \
  --prompt-text "參考音檔裡實際說的話" \
  --text "這是一段較長的測試文字，用來觀察串流首包延遲與每塊到達的間隔。"
```
會印出 **TTFA(首包延遲)/ 每塊間隔 / RTF**。
判讀:TTFA 目標 `<300ms`(理想 `~150ms`),`RTF<1` 表示能即時。第一次跑含暖機,看 run 2 的數字。

### 5.(可選)即時串流伺服器 — 接語音 agent
```bash
# 終端 A:啟動伺服器(載入一次模型)
python scripts/serve_ws.py serve --ref data/ref/spk.wav --prompt-text "參考音檔裡實際說的話"
# 終端 B:連線,從喇叭即時播放
python scripts/serve_ws.py client --text "你好，這是即時串流測試。"
```
協定:client 送文字 → server 逐塊回傳 PCM16,邊生成邊播放。

## 延遲調校

- `--fp16`(預設開):半精度,延遲/顯存雙降。
- `--trt`:啟用 **TensorRT**(需先依 CosyVoice 文件做 TRT 匯出),首包可再降。
- 高併發 / 多路:評估 **vLLM** 後端;單卡高併發時注意 P99 延遲飆高
  ([已知 issue](https://github.com/FunAudioLLM/CosyVoice/issues/1835))。
- 縮小串流 chunk 可降首包,但太小會增加總開銷,需權衡。

## 進階:SFT 微調(可選,品質升級)

zero-shot 已足夠多數情境。若要更穩定的專屬音色,用數小時的單人乾淨錄音
(`wav` + 逐字稿)依 CosyVoice 上游的 `examples/` 微調流程訓練,
得到的 SFT 模型延遲與 zero-shot 相同,但相似度/穩定度更高。

## 退路

- 克隆相似度不足 → **GPT-SoVITS**(中文相似度頂級)或先做 SFT。
- 延遲仍不足 → 開 TensorRT + fp16、縮 chunk,或評估 F5-TTS。

## 檔案結構

```
scripts/
  setup.md             # GPU 機器環境建立
  download_models.py   # 下載 CosyVoice2-0.5B 權重
  prepare_reference.py # 參考音檔 -> 16k 單聲道乾淨片段
  tts_zero_shot.py     # 離線 zero-shot 克隆(品質確認)
  tts_stream.py        # 串流合成 + TTFA/RTF 量測(即時核心)
  serve_ws.py          # WebSocket 串流伺服器 + 即時播放 client
  _bootstrap.py        # 讓腳本找到上游 cosyvoice 套件
requirements.txt       # 本 repo 腳本的額外依賴
```
