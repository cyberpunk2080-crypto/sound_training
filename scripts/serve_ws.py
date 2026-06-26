#!/usr/bin/env python3
"""Optional WebSocket streaming TTS server (+ a tiny realtime-playback client).

SERVER: loads CosyVoice2 once, then for each text message streams back raw
PCM16 audio chunks as they are generated — so a voice-agent frontend can start
playing before synthesis finishes.

    export COSYVOICE_ROOT=/path/to/CosyVoice
    python scripts/serve_ws.py serve \
        --ref data/ref/spk.wav --prompt-text "參考音檔裡實際說的話"

CLIENT (plays audio from your speakers as it arrives, prints TTFA):
    python scripts/serve_ws.py client --text "你好，這是即時串流測試。"

Protocol (intentionally minimal):
  client -> server : text frame  = the sentence to speak
  server -> client : binary frames = little-endian int16 mono PCM @ model SR
  server -> client : text frame "<<END>>"  marks end of utterance
First server message is a text frame: JSON {"sample_rate": <int>}.
"""

import argparse
import asyncio
import json
import os
import time

SR_HINT = 24000  # CosyVoice2 output SR; real value sent in the handshake.


# --------------------------------------------------------------------------- #
# Server
# --------------------------------------------------------------------------- #
def run_server(args):
    from _bootstrap import ensure_cosyvoice_on_path
    ensure_cosyvoice_on_path()

    import numpy as np
    import uvicorn
    from fastapi import FastAPI, WebSocket
    from cosyvoice.cli.cosyvoice import CosyVoice2
    from cosyvoice.utils.file_utils import load_wav

    print("載入 CosyVoice2 ...")
    cosyvoice = CosyVoice2(args.model_dir, load_jit=False, load_trt=args.trt, fp16=args.fp16)
    prompt_speech_16k = load_wav(args.ref, 16000)
    sr = cosyvoice.sample_rate
    print(f"就緒。sample_rate={sr}")

    app = FastAPI()

    @app.websocket("/tts")
    async def tts(ws: WebSocket):
        await ws.accept()
        await ws.send_text(json.dumps({"sample_rate": sr}))
        try:
            while True:
                text = await ws.receive_text()
                if not text:
                    continue
                t0 = time.perf_counter()
                first = True
                # Run the (blocking) generator in a thread so the event loop
                # can flush chunks to the socket promptly.
                loop = asyncio.get_event_loop()
                gen = cosyvoice.inference_zero_shot(
                    text, args.prompt_text, prompt_speech_16k, stream=True
                )
                it = iter(gen)
                while True:
                    out = await loop.run_in_executor(None, lambda: next(it, None))
                    if out is None:
                        break
                    if first:
                        print(f"TTFA = {(time.perf_counter() - t0) * 1000:.1f} ms")
                        first = False
                    pcm = out["tts_speech"].squeeze(0).cpu().numpy()
                    pcm16 = (np.clip(pcm, -1.0, 1.0) * 32767).astype("<i2")
                    await ws.send_bytes(pcm16.tobytes())
                await ws.send_text("<<END>>")
        except Exception as e:  # client disconnect etc.
            print(f"連線結束: {e}")

    uvicorn.run(app, host=args.host, port=args.port)


# --------------------------------------------------------------------------- #
# Client (realtime playback)
# --------------------------------------------------------------------------- #
def run_client(args):
    import numpy as np
    import sounddevice as sd
    import websockets

    async def go():
        uri = f"ws://{args.host}:{args.port}/tts"
        async with websockets.connect(uri, max_size=None) as ws:
            meta = json.loads(await ws.recv())
            sr = int(meta["sample_rate"])
            stream = sd.OutputStream(samplerate=sr, channels=1, dtype="int16")
            stream.start()
            t0 = time.perf_counter()
            await ws.send(args.text)
            first = True
            while True:
                msg = await ws.recv()
                if isinstance(msg, str):
                    if msg == "<<END>>":
                        break
                    continue
                if first:
                    print(f"client 端 TTFA = {(time.perf_counter() - t0) * 1000:.1f} ms")
                    first = False
                stream.write(np.frombuffer(msg, dtype="<i2"))
            stream.stop()
            stream.close()
            print("播放完成。")

    asyncio.run(go())


def main() -> int:
    ap = argparse.ArgumentParser(description="WebSocket streaming TTS server/client")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("serve", help="run the TTS WebSocket server")
    s.add_argument("--model-dir", default="pretrained_models/CosyVoice2-0.5B")
    s.add_argument("--ref", required=True)
    s.add_argument("--prompt-text", required=True)
    s.add_argument("--host", default="0.0.0.0")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--fp16", action="store_true", default=True)
    s.add_argument("--no-fp16", dest="fp16", action="store_false")
    s.add_argument("--trt", action="store_true")

    c = sub.add_parser("client", help="connect and play audio in realtime")
    c.add_argument("--text", required=True)
    c.add_argument("--host", default="127.0.0.1")
    c.add_argument("--port", type=int, default=8765)

    args = ap.parse_args()
    if args.cmd == "serve":
        run_server(args)
    else:
        run_client(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
