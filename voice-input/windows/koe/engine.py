"""sherpa-onnx (SenseVoice) による完全ローカルの音声認識。"""
from __future__ import annotations

from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000
# SenseVoice は長い音声で精度が落ちるので、無音に近い位置で区切って認識する
MAX_CHUNK_SEC = 28
MIN_CHUNK_SEC = 15


def split_long(samples: np.ndarray, sr: int = SAMPLE_RATE) -> list[np.ndarray]:
    """長い音声を MAX_CHUNK_SEC 以下の塊へ。区切りは窓内で最も静かな位置。"""
    max_n, min_n, win = MAX_CHUNK_SEC * sr, MIN_CHUNK_SEC * sr, int(0.3 * sr)
    chunks = []
    while len(samples) > max_n:
        region = samples[min_n:max_n]
        n_win = len(region) // win
        energy = (region[: n_win * win].reshape(n_win, win) ** 2).mean(axis=1)
        cut = min_n + int(energy.argmin()) * win + win // 2
        chunks.append(samples[:cut])
        samples = samples[cut:]
    if len(samples):
        chunks.append(samples)
    return chunks


class Engine:
    def __init__(self, model_dir: Path, language: str = "ja", threads: int = 4):
        import sherpa_onnx

        self._rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=str(model_dir / "model.int8.onnx"),
            tokens=str(model_dir / "tokens.txt"),
            num_threads=threads,
            language=language,
            use_itn=True,  # 句読点と数字の整形
        )

    def transcribe(self, samples: np.ndarray, sr: int = SAMPLE_RATE) -> str:
        samples = np.ascontiguousarray(samples, dtype=np.float32).reshape(-1)
        parts = []
        for chunk in split_long(samples, sr):
            stream = self._rec.create_stream()
            stream.accept_waveform(sr, chunk)
            self._rec.decode_stream(stream)
            parts.append(stream.result.text.strip())
        return "".join(p if _is_cjk_end(p) else p + " " for p in parts if p).strip()


def _is_cjk_end(text: str) -> bool:
    return bool(text) and ord(text[-1]) > 0x2E7F
