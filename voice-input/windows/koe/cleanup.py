"""認識結果の整形: フィラー除去、置換辞書、任意でローカルLLM (Ollama)。"""
from __future__ import annotations

import json
import re
import urllib.request

# はっきりフィラーと分かる語は、文頭か句読点の直後なら常に消す
_JA_STRONG_RE = re.compile(r"(^|[、。！？!?\s])(?:えーっと|えーと|えっとー*|ええと)[、,，]?\s*")
# 普通の語の一部になり得る音 (「あの人」「あー言えば」) は、直後が読点か文末のときだけ消す
_JA_WEAK_RE = re.compile(r"(^|[、。！？!?\s])(?:えー+|あのー+|あのう|あの|うーん+|んー+|あー+|まー+)(?:[、,，]\s*|$)")
_EN_RE = re.compile(r"(^|[\s,.!?])(?:um+|uh+|erm+|hmm+)\b[,.]?\s*", re.IGNORECASE)

LLM_PROMPT = (
    "次の文章は音声入力の書き起こしです。意味と言い回しを変えずに、"
    "言い淀み・言い直し・重複だけを取り除き、句読点を整えてください。"
    "要約や追記はせず、整形後の文章だけを出力してください。\n\n{text}"
)


def remove_fillers(text: str) -> str:
    prev = None
    while prev != text:  # 連続するフィラー (「えー、あのー、」) を消し切る
        prev = text
        text = _JA_STRONG_RE.sub(r"\1", text)
        text = _JA_WEAK_RE.sub(r"\1", text)
        text = _EN_RE.sub(r"\1", text)
    text = re.sub(r"^[、,，。.\s]+", "", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def llm_polish(text: str, cfg: dict) -> str:
    """Ollama で整形。失敗や不自然な結果のときは元の文章を返す。"""
    body = json.dumps(
        {
            "model": cfg["model"],
            "prompt": LLM_PROMPT.format(text=text),
            "stream": False,
            "options": {"temperature": 0},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        cfg["url"].rstrip("/") + "/api/generate", data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=cfg.get("timeout_sec", 20)) as res:
            out = json.loads(res.read().decode("utf-8")).get("response", "").strip()
    except Exception as e:  # LLM は任意機能なので、落とさず素通しする
        print(f"[koe] LLM整形をスキップ: {e}")
        return text
    # 整形のはずが大きく伸び縮みしていたら、言い換えや回答をしたとみなして捨てる
    if not out or len(out) > len(text) * 1.3 + 10 or len(out) < len(text) * 0.4:
        return text
    return out


def clean(text: str, cfg: dict) -> str:
    text = text.strip()
    if not text:
        return ""
    if cfg.get("remove_fillers", True):
        text = remove_fillers(text)
    for src, dst in (cfg.get("replacements") or {}).items():
        if src:
            text = text.replace(src, dst)
    llm = cfg.get("llm") or {}
    if text and llm.get("enabled"):
        text = llm_polish(text, llm)
    return text
