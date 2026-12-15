"""音声認識モデル (SenseVoice int8, 約230MB) の取得。初回だけネットワークを使う。"""
from __future__ import annotations

import shutil
import tarfile
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from .config import app_dir

NAME = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{NAME}.tar.bz2"


def model_dir() -> Path:
    return app_dir() / "models" / NAME


def is_ready() -> bool:
    d = model_dir()
    return (d / "model.int8.onnx").exists() and (d / "tokens.txt").exists() and (d / ".ready").exists()


def ensure(progress: Optional[Callable[[int, int], None]] = None) -> Path:
    """モデルが無ければダウンロードして展開する。progress(done_bytes, total_bytes)。"""
    if is_ready():
        return model_dir()
    root = app_dir() / "models"
    root.mkdir(parents=True, exist_ok=True)
    archive = root / (NAME + ".tar.bz2.part")
    with urllib.request.urlopen(URL, timeout=60) as res, open(archive, "wb") as f:
        total = int(res.headers.get("Content-Length") or 0)
        done = 0
        while True:
            buf = res.read(1 << 20)
            if not buf:
                break
            f.write(buf)
            done += len(buf)
            if progress:
                progress(done, total)
        if total and done != total:
            raise IOError(f"ダウンロードが途中で切れました ({done}/{total} bytes)")
    shutil.rmtree(model_dir(), ignore_errors=True)
    with tarfile.open(archive, "r:bz2") as tar:
        try:
            tar.extractall(root, filter="data")
        except TypeError:  # Python < 3.12
            tar.extractall(root)
    archive.unlink()
    (model_dir() / ".ready").write_text("ok")
    return model_dir()
