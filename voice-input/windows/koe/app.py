"""常駐アプリ本体: ホットキー → 録音 → 認識 → 整形 → カーソル位置へ貼り付け。"""
from __future__ import annotations

import os
import queue
import sys
import threading
import time

import numpy as np

from . import cleanup, config, model
from .engine import SAMPLE_RATE, Engine

TAP_SEC = 0.35  # これより短い押下は「タップ」= ハンズフリー録音の開始
MIN_AUDIO_SEC = 0.3
MAX_AUDIO_SEC = 600

IDLE, RECORDING, BUSY = "idle", "recording", "busy"


class Recorder:
    def __init__(self, device=None):
        self._device = device
        self._stream = None
        self._frames: list[np.ndarray] = []
        self._lock = threading.Lock()

    def start(self):
        import sounddevice as sd

        self._frames = []
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32", device=self._device, callback=self._on_audio
        )
        self._stream.start()

    def _on_audio(self, indata, frames, time_info, status):
        with self._lock:
            self._frames.append(indata[:, 0].copy())

    def seconds(self) -> float:
        with self._lock:
            return sum(len(f) for f in self._frames) / SAMPLE_RATE

    def stop(self) -> np.ndarray:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        with self._lock:
            frames, self._frames = self._frames, []
        return np.concatenate(frames) if frames else np.zeros(0, dtype=np.float32)


def paste_text(text: str, restore: bool = True):
    """クリップボード経由で貼り付ける (日本語を確実に入れるため)。"""
    import pyperclip
    from pynput.keyboard import Controller, Key

    old = None
    if restore:
        try:
            old = pyperclip.paste()
        except Exception:
            old = None
    pyperclip.copy(text)
    time.sleep(0.05)
    kb = Controller()
    with kb.pressed(Key.ctrl):
        kb.press("v")
        kb.release("v")
    if restore and old is not None:
        time.sleep(0.4)  # 貼り付け先がクリップボードを読み終えるのを待つ
        try:
            pyperclip.copy(old)
        except Exception:
            pass


class Overlay:
    """画面下部の小さな状態表示。tkinter はメインスレッドで動かす。"""

    def __init__(self):
        import tkinter as tk

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", 0.92)
        except Exception:
            pass
        self.label = tk.Label(
            self.root, text="", fg="white", bg="#222222", padx=18, pady=8, font=("Yu Gothic UI", 11, "bold")
        )
        self.label.pack()
        self.root.withdraw()
        self._q: queue.Queue = queue.Queue()
        self._hide_job = None
        self.root.after(50, self._poll)

    def show(self, text: str, color: str = "#222222", hide_after: float = 0):
        self._q.put((text, color, hide_after))

    def hide(self):
        self._q.put(None)

    def quit(self):
        self._q.put("quit")

    def _poll(self):
        try:
            while True:
                item = self._q.get_nowait()
                if item == "quit":
                    self.root.destroy()
                    return
                if self._hide_job:
                    self.root.after_cancel(self._hide_job)
                    self._hide_job = None
                if item is None:
                    self.root.withdraw()
                    continue
                text, color, hide_after = item
                self.label.config(text=text, bg=color)
                self.root.update_idletasks()
                w, h = self.root.winfo_reqwidth(), self.root.winfo_reqheight()
                x = (self.root.winfo_screenwidth() - w) // 2
                y = self.root.winfo_screenheight() - h - 90
                self.root.geometry(f"+{x}+{y}")
                self.root.deiconify()
                if hide_after:
                    self._hide_job = self.root.after(int(hide_after * 1000), self.root.withdraw)
        except queue.Empty:
            pass
        self.root.after(50, self._poll)

    def run(self):
        self.root.mainloop()


class App:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.state = IDLE
        self.engine: Engine | None = None
        self.recorder = Recorder(cfg.get("input_device"))
        self.overlay = Overlay()
        self._lock = threading.Lock()
        self._key_down = False
        self._press_time = 0.0
        self._handsfree = False
        self._tray = None
        self._listener = None

    # ---- 起動 ----
    def run(self):
        threading.Thread(target=self._load, daemon=True).start()
        self._start_tray()
        self._start_hotkey()
        self.overlay.run()

    def _load(self):
        try:
            if not model.is_ready():
                def prog(done, total):
                    pct = f"{done * 100 // total}%" if total else f"{done >> 20}MB"
                    self.overlay.show(f"音声モデルをダウンロード中… {pct}")
                model.ensure(prog)
            self.overlay.show("音声モデルを読み込み中…")
            self.engine = Engine(model.model_dir(), self.cfg["language"], self.cfg["threads"])
            self.overlay.show(f"準備完了 — [{self.cfg['hotkey']}] を押しながら話す", "#1b5e20", hide_after=4)
        except Exception as e:
            self.overlay.show(f"起動に失敗: {e}", "#b71c1c")

    def _start_tray(self):
        import pystray
        from PIL import Image, ImageDraw

        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((4, 4, 60, 60), fill="#1565c0")
        d.rounded_rectangle((25, 12, 39, 38), radius=7, fill="white")
        d.arc((18, 22, 46, 46), start=0, end=180, fill="white", width=4)
        d.line((32, 46, 32, 54), fill="white", width=4)

        def open_config(icon, item):
            path = str(config.config_path())
            if sys.platform == "win32":
                os.startfile(path)  # noqa: S606
            else:
                print(path)

        menu = pystray.Menu(
            pystray.MenuItem(f"ホットキー: {self.cfg['hotkey']}", None, enabled=False),
            pystray.MenuItem("設定ファイルを開く (変更後は再起動)", open_config),
            pystray.MenuItem("終了", lambda icon, item: self.quit()),
        )
        self._tray = pystray.Icon("koe", img, "Koe 音声入力", menu)
        self._tray.run_detached()

    def _start_hotkey(self):
        from pynput import keyboard

        name = self.cfg["hotkey"]
        target = getattr(keyboard.Key, name, None)
        if target is None:
            if len(name) == 1:
                target = keyboard.KeyCode.from_char(name)
            else:
                raise SystemExit(f"config.json の hotkey '{name}' は使えないキー名です")

        def on_press(key):
            if key == target and not self._key_down:
                self._key_down = True
                self._on_key_press()

        def on_release(key):
            if key == target:
                self._key_down = False
                self._on_key_release()

        self._listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        self._listener.start()

    def quit(self):
        if self._listener:
            self._listener.stop()
        if self._tray:
            self._tray.stop()
        self.overlay.quit()

    # ---- ホットキー ----
    def _on_key_press(self):
        with self._lock:
            if self.state == IDLE:
                if self.engine is None:
                    return
                try:
                    self.recorder.start()
                except Exception as e:
                    self.overlay.show(f"マイクを開けません: {e}", "#b71c1c", hide_after=4)
                    return
                self.state = RECORDING
                self._handsfree = False
                self._press_time = time.monotonic()
                self.overlay.show("● 録音中", "#c62828")
            elif self.state == RECORDING and self._handsfree:
                self._finish()

    def _on_key_release(self):
        with self._lock:
            if self.state != RECORDING or self._handsfree:
                return
            if time.monotonic() - self._press_time < TAP_SEC:
                self._handsfree = True
                self.overlay.show("● 録音中 (もう一度押すと終了)", "#c62828")
                threading.Thread(target=self._watchdog, daemon=True).start()
            else:
                self._finish()

    def _watchdog(self):
        while True:
            time.sleep(1)
            with self._lock:
                if self.state != RECORDING:
                    return
                if self.recorder.seconds() > MAX_AUDIO_SEC:
                    self._finish()
                    return

    def _finish(self):
        """ロックを持った状態で呼ぶ。録音を止めて認識スレッドへ渡す。"""
        audio = self.recorder.stop()
        if len(audio) < MIN_AUDIO_SEC * SAMPLE_RATE:
            self.state = IDLE
            self.overlay.hide()
            return
        self.state = BUSY
        self.overlay.show("認識中…", "#37474f")
        threading.Thread(target=self._transcribe, args=(audio,), daemon=True).start()

    def _transcribe(self, audio: np.ndarray):
        try:
            text = cleanup.clean(self.engine.transcribe(audio), self.cfg)
            if text:
                paste_text(text, self.cfg.get("restore_clipboard", True))
                self.overlay.hide()
            else:
                self.overlay.show("(音声を認識できませんでした)", "#37474f", hide_after=1.5)
        except Exception as e:
            self.overlay.show(f"エラー: {e}", "#b71c1c", hide_after=4)
        finally:
            with self._lock:
                self.state = IDLE
