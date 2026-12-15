import numpy as np

from koe import cleanup, config
from koe.engine import MAX_CHUNK_SEC, SAMPLE_RATE, split_long

CFG = {"remove_fillers": True, "replacements": {}, "llm": {"enabled": False}}


def test_removes_leading_and_chained_fillers():
    assert cleanup.remove_fillers("えーと、今日は会議があります。") == "今日は会議があります。"
    assert cleanup.remove_fillers("えー、あのー、明日でお願いします。") == "明日でお願いします。"
    assert cleanup.remove_fillers("了解です。えっと、次に進みます。") == "了解です。次に進みます。"
    assert cleanup.remove_fillers("あの、すみません。") == "すみません。"


def test_keeps_real_words():
    for s in ["あの人に聞いてください。", "ええ、そうです。", "まあまあの出来です。", "絵を描きました。", "あー言えばこう言う。"]:
        assert cleanup.remove_fillers(s) == s


def test_english_fillers():
    assert cleanup.remove_fillers("Um, I think, uh, we should go.") == "I think, we should go."
    assert cleanup.remove_fillers("The umbrella is here.") == "The umbrella is here."


def test_replacements_and_empty():
    cfg = dict(CFG, replacements={"クロード": "Claude"})
    assert cleanup.clean("えー、クロードを使います。", cfg) == "Claudeを使います。"
    assert cleanup.clean("  ", cfg) == ""
    assert cleanup.clean("えーと、", cfg) == ""


def test_llm_failure_falls_back():
    cfg = dict(CFG, llm={"enabled": True, "url": "http://127.0.0.1:9", "model": "x", "timeout_sec": 1})
    assert cleanup.clean("今日は晴れです。", cfg) == "今日は晴れです。"


def test_split_long_cuts_at_silence():
    sr = SAMPLE_RATE
    rng = np.random.default_rng(0)
    audio = rng.normal(0, 0.1, 70 * sr).astype(np.float32)
    audio[20 * sr : 21 * sr] = 0  # 無音区間
    chunks = split_long(audio, sr)
    assert sum(len(c) for c in chunks) == len(audio)
    assert all(len(c) <= MAX_CHUNK_SEC * sr for c in chunks)
    assert 20 * sr <= len(chunks[0]) <= 21 * sr
    assert len(split_long(audio[: 5 * sr], sr)) == 1


def test_config_merge(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert config.load()["hotkey"] == "ctrl_r"
    config.config_path().write_text('{"hotkey": "f9", "llm": {"enabled": true}}', encoding="utf-8")
    cfg = config.load()
    assert cfg["hotkey"] == "f9" and cfg["llm"]["enabled"] and cfg["llm"]["model"] == "gemma3:4b"
