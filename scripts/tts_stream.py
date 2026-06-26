#!/usr/bin/env python3
"""Streaming zero-shot synthesis — the REALTIME core. Measures TTFA.

Runs CosyVoice2 with stream=True so audio chunks arrive incrementally, and
reports:
  - TTFA  (time-to-first-audio): wall time until the FIRST chunk is ready,
  - per-chunk arrival intervals,
  - RTF   (real-time factor): compute_time / audio_duration  (<1.0 = realtime).

Example:
    export COSYVOICE_ROOT=/path/to/CosyVoice
    python scripts/tts_stream.py \
        --ref data/ref/spk.wav \
        --prompt-text "參考音檔裡實際說的話" \
        --text "這是一段較長的測試文字，用來觀察串流首包延遲與每塊到達的間隔。" \
        --out output/stream.wav

Notes:
  - First run includes model warm-up; the TTFA that matters is from run #2+.
    Use --runs 3 to print warm-up-excluded numbers.
  - Lower latency knobs: --fp16 (default on), and TensorRT via --trt
    (needs CosyVoice's TRT export; see README 延遲調校).
"""

import argparse
import os
import time

from _bootstrap import ensure_cosyvoice_on_path

ensure_cosyvoice_on_path()

import torch  # noqa: E402
import torchaudio  # noqa: E402
from cosyvoice.cli.cosyvoice import CosyVoice2  # noqa: E402
from cosyvoice.utils.file_utils import load_wav  # noqa: E402


def synth_once(cosyvoice, text, prompt_text, prompt_speech_16k, label=""):
    """Run one streaming synthesis; return (ttfa, total, chunks, audio_sec)."""
    chunks = []
    intervals = []
    t0 = time.perf_counter()
    last = t0
    ttfa = None
    for out in cosyvoice.inference_zero_shot(
        text, prompt_text, prompt_speech_16k, stream=True
    ):
        now = time.perf_counter()
        if ttfa is None:
            ttfa = now - t0
        intervals.append(now - last)
        last = now
        chunks.append(out["tts_speech"])
    total = time.perf_counter() - t0

    audio = torch.cat(chunks, dim=1) if chunks else torch.zeros(1, 0)
    audio_sec = audio.shape[1] / cosyvoice.sample_rate if audio.numel() else 0.0
    rtf = (total / audio_sec) if audio_sec else float("nan")

    print(f"[{label}] 首包 TTFA = {ttfa * 1000:7.1f} ms | "
          f"塊數 = {len(chunks):3d} | 總算 = {total * 1000:7.1f} ms | "
          f"音長 = {audio_sec:5.2f} s | RTF = {rtf:.3f}")
    if intervals:
        avg_iv = sum(intervals[1:]) / max(1, len(intervals) - 1)
        print(f"      首塊後平均每塊間隔 = {avg_iv * 1000:.1f} ms "
              f"(< 該塊音長即可邊出邊播不卡)")
    return ttfa, total, audio


def main() -> int:
    ap = argparse.ArgumentParser(description="CosyVoice2 streaming synthesis + latency")
    ap.add_argument("--model-dir", default="pretrained_models/CosyVoice2-0.5B")
    ap.add_argument("--ref", required=True)
    ap.add_argument("--prompt-text", required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", default="output/stream.wav")
    ap.add_argument("--runs", type=int, default=2,
                    help="runs to execute; run #1 is warm-up (default 2)")
    ap.add_argument("--fp16", action="store_true", default=True)
    ap.add_argument("--no-fp16", dest="fp16", action="store_false")
    ap.add_argument("--trt", action="store_true", help="enable TensorRT (needs export)")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)

    cosyvoice = CosyVoice2(args.model_dir, load_jit=False, load_trt=args.trt, fp16=args.fp16)
    prompt_speech_16k = load_wav(args.ref, 16000)

    last_audio = None
    for r in range(1, args.runs + 1):
        label = "warm-up" if r == 1 and args.runs > 1 else f"run {r}"
        _, _, last_audio = synth_once(
            cosyvoice, args.text, args.prompt_text, prompt_speech_16k, label
        )

    if last_audio is not None and last_audio.numel():
        torchaudio.save(args.out, last_audio, cosyvoice.sample_rate)
        print(f"\n已輸出最後一段串流結果: {args.out}")
    print("\n判讀:首包 TTFA 目標 <300ms(理想 ~150ms);RTF<1 表示能即時。")
    print("要更低 → 開 --trt(TensorRT)、確認 --fp16、或走 vLLM 後端(見 README)。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
