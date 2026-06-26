"""Shared bootstrap: make the upstream `cosyvoice` package importable.

Set COSYVOICE_ROOT to your cloned FunAudioLLM/CosyVoice checkout, e.g.:
    export COSYVOICE_ROOT=/path/to/CosyVoice

This adds the repo root and its third_party/Matcha-TTS to sys.path so
`from cosyvoice.cli.cosyvoice import CosyVoice2` works.
"""

import os
import sys


def ensure_cosyvoice_on_path() -> None:
    root = os.environ.get("COSYVOICE_ROOT")
    if not root:
        # If this file was copied INTO the CosyVoice repo, the package is local.
        try:
            import cosyvoice  # noqa: F401
            return
        except ImportError:
            pass
        sys.exit(
            "請先設定 COSYVOICE_ROOT 指向 clone 的 CosyVoice 目錄,例如:\n"
            "  export COSYVOICE_ROOT=/path/to/CosyVoice\n"
            "(見 scripts/setup.md)"
        )
    matcha = os.path.join(root, "third_party", "Matcha-TTS")
    for p in (root, matcha):
        if p not in sys.path:
            sys.path.insert(0, p)
