#!/usr/bin/env python3
"""Offline zero-shot voice cloning with CosyVoice2 — quality sanity check.

Synthesizes target text in the cloned voice and writes wav file(s). Use this
first to confirm the clone SOUNDS like your target speaker before worrying
about streaming latency.

Example:
    export COSYVOICE_ROOT=/path/to/CosyVoice
    python scripts/tts_zero_shot.py \
        --ref data/ref/spk.wav \
        --prompt-text "參考音檔裡實際說的話" \
        --text "你好，這是用克隆音色合成的第一句測試。" \
        --out output/zs
"""

import argparse
import os

from _bootstrap import ensure_cosyvoice_on_path

ensure_cosyvoice_on_path()

import torchaudio  # noqa: E402
from cosyvoice.cli.cosyvoice import CosyVoice2  # noqa: E402
from cosyvoice.utils.file_utils import load_wav  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="CosyVoice2 zero-shot synthesis")
    ap.add_argument("--model-dir", default="pretrained_models/CosyVoice2-0.5B")
    ap.add_argument("--ref", required=True, help="16k reference clip (prepare_reference.py)")
    ap.add_argument("--prompt-text", required=True, help="exact transcript of the reference clip")
    ap.add_argument("--text", required=True, help="text to synthesize")
    ap.add_argument("--out", default="output/zs", help="output prefix (writes <out>_<i>.wav)")
    ap.add_argument("--fp16", action="store_true", default=True)
    ap.add_argument("--no-fp16", dest="fp16", action="store_false")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)

    cosyvoice = CosyVoice2(args.model_dir, load_jit=False, load_trt=False, fp16=args.fp16)
    prompt_speech_16k = load_wav(args.ref, 16000)

    n = 0
    for i, out in enumerate(cosyvoice.inference_zero_shot(
        args.text, args.prompt_text, prompt_speech_16k, stream=False
    )):
        path = f"{args.out}_{i}.wav"
        torchaudio.save(path, out["tts_speech"], cosyvoice.sample_rate)
        print(f"已輸出: {path}")
        n += 1

    print(f"\n完成 ✅ 共 {n} 段。試聽確認音色是否像目標說話人。")
    print("若像 → 跑 tts_stream.py 量測即時延遲;若不夠像 → 換更乾淨/更長參考音檔,或做 SFT 微調。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
