#!/usr/bin/env python3
"""Prepare a clean reference clip of the TARGET speaker for zero-shot cloning.

CosyVoice2 clones from a short prompt clip (3–10s is ideal). This script:
  - loads any audio file,
  - converts to 16 kHz mono,
  - trims leading/trailing silence,
  - optionally clips to a max duration,
  - writes a clean .wav ready for load_wav(path, 16000).

Usage:
    python scripts/prepare_reference.py input.m4a -o data/ref/spk.wav
    python scripts/prepare_reference.py input.wav -o out.wav --max-sec 10

After running, write down the EXACT transcript of what is said in the clip —
you pass it as --prompt-text to tts_zero_shot.py / tts_stream.py.
"""

import argparse
import os

import librosa
import numpy as np
import soundfile as sf

TARGET_SR = 16000


def main() -> int:
    ap = argparse.ArgumentParser(description="Clean a reference clip to 16k mono")
    ap.add_argument("input", help="any audio file (wav/mp3/m4a/flac/...)")
    ap.add_argument("-o", "--out", default="data/ref/reference.wav")
    ap.add_argument("--max-sec", type=float, default=10.0,
                    help="clip to at most N seconds (0 = keep full, default 10)")
    ap.add_argument("--top-db", type=float, default=30.0,
                    help="silence trim threshold in dB (default 30)")
    args = ap.parse_args()

    y, _ = librosa.load(args.input, sr=TARGET_SR, mono=True)
    if y.size == 0:
        print("讀到空音訊,請檢查輸入檔。")
        return 1

    # Trim silence from both ends.
    y, _ = librosa.effects.trim(y, top_db=args.top_db)

    if args.max_sec and args.max_sec > 0:
        max_samples = int(args.max_sec * TARGET_SR)
        if y.shape[0] > max_samples:
            y = y[:max_samples]

    # Peak-normalize gently to avoid clipping while keeping headroom.
    peak = float(np.max(np.abs(y))) or 1.0
    y = (y / peak) * 0.95

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    sf.write(args.out, y, TARGET_SR, subtype="PCM_16")

    dur = y.shape[0] / TARGET_SR
    print(f"已輸出 16k 單聲道參考音檔: {args.out}  ({dur:.2f}s)")
    if dur < 3:
        print("⚠️  少於 3 秒,克隆相似度可能不足;建議 3–10 秒乾淨人聲。")
    print("\n下一步:記下這段音檔的「逐字稿」,合成時用 --prompt-text 傳入。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
