#!/usr/bin/env python3
"""Download the CosyVoice2-0.5B weights into ./pretrained_models/.

Usage:
    python scripts/download_models.py                # ModelScope (fastest in CN)
    python scripts/download_models.py --source hf    # HuggingFace mirror
    python scripts/download_models.py --out /data/models

The streaming/zero-shot scripts default to ./pretrained_models/CosyVoice2-0.5B,
so keep --out as the repo root unless you also pass --model-dir to those scripts.
"""

import argparse
import os
import sys


def main() -> int:
    ap = argparse.ArgumentParser(description="Download CosyVoice2-0.5B weights")
    ap.add_argument("--source", choices=["modelscope", "hf"], default="modelscope")
    ap.add_argument("--out", default="pretrained_models",
                    help="parent dir to place CosyVoice2-0.5B/ (default: ./pretrained_models)")
    args = ap.parse_args()

    target = os.path.join(args.out, "CosyVoice2-0.5B")
    os.makedirs(args.out, exist_ok=True)

    if args.source == "modelscope":
        try:
            from modelscope import snapshot_download
        except ImportError:
            print("缺少 modelscope:  pip install modelscope", file=sys.stderr)
            return 1
        print(f"[ModelScope] 下載 iic/CosyVoice2-0.5B -> {target}")
        snapshot_download("iic/CosyVoice2-0.5B", local_dir=target)
    else:
        try:
            from huggingface_hub import snapshot_download
        except ImportError:
            print("缺少 huggingface_hub:  pip install huggingface_hub", file=sys.stderr)
            return 1
        print(f"[HuggingFace] 下載 FunAudioLLM/CosyVoice2-0.5B -> {target}")
        snapshot_download("FunAudioLLM/CosyVoice2-0.5B", local_dir=target)

    print(f"\n完成 ✅  權重位於: {target}")
    print("下一步:  python scripts/tts_zero_shot.py --help")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
