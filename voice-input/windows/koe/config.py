"""設定ファイルの読み書き。初回起動時に既定値で config.json を作る。"""
from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

DEFAULTS = {
    # 押している間だけ録音。短く1回押すとハンズフリー録音(もう一度押すと終了)。
    # pynput のキー名: ctrl_r, alt_r, shift_r, f8, f9, pause, insert など
    "hotkey": "ctrl_r",
    # ja / en / zh / ko / yue / auto
    "language": "ja",
    "threads": 4,
    # 入力デバイス番号 (null なら既定のマイク)。`python -m koe --devices` で一覧
    "input_device": None,
    "remove_fillers": True,
    # 認識結果の置換辞書 {"誤認識": "正しい表記"}
    "replacements": {},
    # 貼り付け後にクリップボードを元へ戻す
    "restore_clipboard": True,
    # ローカルLLM (Ollama) による整形。使う場合は Ollama を起動して enabled を true に
    "llm": {
        "enabled": False,
        "url": "http://localhost:11434",
        "model": "gemma3:4b",
        "timeout_sec": 20,
    },
}


def app_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    d = Path(base) / "Koe"
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    return app_dir() / "config.json"


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and k != "replacements":
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load() -> dict:
    p = config_path()
    if not p.exists():
        p.write_text(json.dumps(DEFAULTS, ensure_ascii=False, indent=2), encoding="utf-8")
        return copy.deepcopy(DEFAULTS)
    try:
        user = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"[koe] config.json を読めないため既定値で起動します: {e}")
        return copy.deepcopy(DEFAULTS)
    return _merge(DEFAULTS, user)
