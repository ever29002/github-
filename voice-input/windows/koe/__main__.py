from __future__ import annotations

import argparse
import sys
import time


def _print_progress(done: int, total: int):
    if total:
        print(f"\r  モデルをダウンロード中 {done * 100 // total}% ({done >> 20}/{total >> 20} MB)", end="", flush=True)


def main():
    for stream in (sys.stdout, sys.stderr):  # Windows のコンソールでも日本語を出せるように
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(prog="koe", description="ローカル音声入力")
    ap.add_argument("--file", help="WAVファイル (16bit) を認識して結果を表示する")
    ap.add_argument("--selftest", action="store_true", help="モデル同梱の日本語音声で動作確認する")
    ap.add_argument("--devices", action="store_true", help="入力デバイスの一覧を表示する")
    args = ap.parse_args()

    from . import cleanup, config, model

    if args.devices:
        import sounddevice as sd

        print(sd.query_devices())
        return

    cfg = config.load()

    if args.file or args.selftest:
        import wave

        import numpy as np

        from .engine import Engine

        mdir = model.ensure(_print_progress)
        print()
        path = args.file or str(mdir / "test_wavs" / "ja.wav")
        with wave.open(path, "rb") as w:
            if w.getsampwidth() != 2:
                raise SystemExit("16bit PCM の WAV を指定してください")
            sr = w.getframerate()
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
            if w.getnchannels() > 1:
                pcm = pcm.reshape(-1, w.getnchannels()).mean(axis=1)
        samples = pcm.astype(np.float32) / 32768.0
        engine = Engine(mdir, cfg["language"], cfg["threads"])
        t = time.time()
        raw = engine.transcribe(samples, sr)
        dt = time.time() - t
        print(f"音声 {len(samples) / sr:.1f}秒 → 認識 {dt:.2f}秒")
        print("認識結果:", raw)
        print("整形後  :", cleanup.clean(raw, cfg))
        if args.selftest and not raw:
            raise SystemExit("selftest 失敗: 認識結果が空です")
        return

    from .app import App

    App(cfg).run()


if __name__ == "__main__":
    main()
