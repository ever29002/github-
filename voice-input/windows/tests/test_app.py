"""ホットキーの状態遷移の確認。tkinter がある環境 (Windows CI) では実際のオーバーレイも動かす。"""
import time

import numpy as np
import pytest

from koe import app as app_mod
from koe.engine import SAMPLE_RATE

CFG = {"hotkey": "ctrl_r", "language": "ja", "threads": 1, "input_device": None,
       "remove_fillers": True, "replacements": {}, "restore_clipboard": False, "llm": {"enabled": False}}


class FakeOverlay:
    def show(self, *a, **k): pass
    def hide(self): pass
    def quit(self): pass


class FakeRecorder:
    def __init__(self, sec): self.sec, self.started = sec, 0
    def start(self): self.started += 1
    def seconds(self): return self.sec
    def stop(self): return np.zeros(int(self.sec * SAMPLE_RATE), dtype=np.float32)


class FakeEngine:
    def transcribe(self, audio): return "えーと、テストです。"


@pytest.fixture
def make_app(monkeypatch):
    pasted = []
    monkeypatch.setattr(app_mod, "paste_text", lambda text, restore=True: pasted.append(text))
    try:
        import tkinter
        tkinter.Tk().destroy()
    except Exception:
        monkeypatch.setattr(app_mod, "Overlay", FakeOverlay)

    def factory(sec=1.0):
        a = app_mod.App(CFG)
        a.recorder = FakeRecorder(sec)
        a.engine = FakeEngine()
        return a, pasted
    return factory


def wait_idle(a):
    for _ in range(100):
        if a.state == app_mod.IDLE:
            return
        time.sleep(0.02)
    raise AssertionError("IDLE に戻らない")


def test_hold_to_talk(make_app):
    a, pasted = make_app()
    a._on_key_press()
    assert a.state == app_mod.RECORDING
    time.sleep(app_mod.TAP_SEC + 0.1)
    a._on_key_release()
    wait_idle(a)
    assert pasted == ["テストです。"]


def test_tap_for_handsfree(make_app):
    a, pasted = make_app()
    a._on_key_press(); a._on_key_release()  # 短いタップ → 録音継続
    assert a.state == app_mod.RECORDING and a._handsfree
    a._on_key_press()  # 2回目で終了
    a._on_key_release()
    wait_idle(a)
    assert pasted == ["テストです。"] and a.recorder.started == 1


def test_too_short_is_ignored(make_app):
    a, pasted = make_app(sec=0.1)
    a._on_key_press()
    time.sleep(app_mod.TAP_SEC + 0.1)
    a._on_key_release()
    assert a.state == app_mod.IDLE and pasted == []


def test_ignored_until_model_loaded(make_app):
    a, pasted = make_app()
    a.engine = None
    a._on_key_press(); a._on_key_release()
    assert a.state == app_mod.IDLE and a.recorder.started == 0
