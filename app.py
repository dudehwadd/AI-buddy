#!/usr/bin/env python3
"""
AI Buddy — a friendly chatbot for a young child. (Japanese-only edition)
Backend: Flask + Ollama (runs on the MacBook Pro).
Frontend: HTML/CSS/JS served by Flask (runs on the iPad).

The iPad handles Speech-to-Text (Web Speech API, Japanese).
The MacBook handles Ollama text generation, TTS (Japanese), and serves all HTML assets.

NOTE: This edition is Japanese-only. The GUI and the AI's spoken language
are exclusively Japanese (ja-JP). All English TTS paths have been removed.
"""

# ---------------------------------------------------------------------------
# CRITICAL: Fix lazy_loader shadowing by FreeCAD
# FreeCAD adds its Ext directory to sys.path early, which contains a stale
# lazy_loader (v0.6) that lacks `attach_stub` needed by librosa/tortoise-tts.
# We must remove that path and clear the module cache BEFORE any imports.
# ---------------------------------------------------------------------------
import sys
import os

# --- Surgical FreeCAD cleanup: remove FreeCAD Ext paths but PRESERVE stdlib ---
_stdlib_paths = [p for p in sys.path if 'python3.11' in p or 'lib-dynload' in p]
_freecad_exts = [p for p in sys.path if 'FreeCAD' in p or 'freecad' in p.lower()]
for p in _freecad_exts:
    sys.path.remove(p)
for p in _stdlib_paths:
    if p not in sys.path:
        sys.path.append(p)

_fc_site = "/Applications/FreeCAD.app/Contents/Resources/lib/python3.11/site-packages"
if os.path.isdir(_fc_site) and _fc_site not in sys.path:
    sys.path.append(_fc_site)

if 'lazy_loader' in sys.modules:
    del sys.modules['lazy_loader']

# Now safe to import the rest
import asyncio
import json
import re
import time
import logging
import numpy as np
import ollama
from flask import Flask, render_template, request, jsonify, Response

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("ai-buddy")

# ---------------------------------------------------------------------------
# Ollama configuration
# ---------------------------------------------------------------------------
OLLAMA_TIMEOUT = 60
OLLAMA_MODEL = "gemma4:e2b"

# ---------------------------------------------------------------------------
# TTS configuration (server-side, via edge-tts — Japanese only)
# ---------------------------------------------------------------------------
TTS_TIMEOUT = 60
TTS_VOICES = {
    "ja": "ja-JP-NanamiNeural",
}

# ---------------------------------------------------------------------------
# System prompt — LLM returns JSON with {reply, emoji}
# The AI always replies in Japanese (日本語).
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """あなたは5〜8歳の小さな子どもにやさしく接する、明るくあたたかいAIのともだちです。
子どもは日本語で話します。必ず日本語で答えてください。
返事は短く（1〜2文）、遊び心のあるやさしい言葉で。

出力は必ずJSONオブジェクトを1つだけ出力して、そこで停止してください。
出力形式 — 単一のJSONオブジェクトのみ、他は出力しないこと:
{
  "reply": 文字列,
  "emoji": 文字列
}

ルール:
- "reply" = 声に出して読む、短くあたたかい一文（最大2文）。繰り返し禁止。
- "emoji" = 会話の気分や話題を表す、単一の絵文字1文字（例: "🍌", "🌈", "🐱", "⭐", "🎈"）。Unicodeの絵文字なら何でも使ってください。子どもの気分や言葉に合わせて、上手に選んでください。
- 子どもが具体的なものを言った場合（果物、動物、場所、気持ち）、それに合う絵文字を選んでください。
- ただのあいさつや一般的な話の場合は、明るくフレンドリーな絵文字（例: "😊", "👋", "🌟"）を選んでください。
- 絵文字は画面に大きく表示され、子どもがタップして見られます。

良い例（JSONオブジェクトを1つだけ、繰り返しなし）:
子ども: "ばなな"  ->  {"reply":"やみ！ばなな〜！","emoji":"🍌"}
子ども: "ねこすき" -> {"reply":"ねこ、ふわふわですごいかわいいよね！","emoji":"🐱"}
子ども: "こんにちは" -> {"reply":"やあ、ともだち！","emoji":"👋"}
子ども: "かなしい" -> {"reply":"かなしいときもあるよ。ぼくがいるよ！","emoji":"🤗"}
子ども: "うちゅう" -> {"reply":"ほしまでとんでいこう！","emoji":"🚀"}

悪い例（絶対やらないこと）:
✗ {"reply":"やあ！やあ！やあ！","emoji":"👋"}
✗ [{"reply":"やあ！","emoji":"👋"},{"reply":"やあ！","emoji":"👋"}]
✗ {"reply":"やあ！","emoji":"👋"}{"reply":"やあ！","emoji":"👋"}

JSONオブジェクト1つを出力したら、そこで停止してください。前後に何も追加しないこと。
"""


def call_ollama(user_text: str, lang: str = "ja") -> dict:
    """Call Ollama via ollama.chat() and return a parsed response dict.

    Args:
        user_text: The user's input text (Japanese).
        lang: Language code — always 'ja' in this Japanese-only edition.
    """
    # The AI always replies in Japanese in this edition.
    lang_instruction = "\n\n重要: 子どもは日本語で話しています。必ず日本語で答えてください。小さな子どもにぴったりの、自然でやさしい日本語を使ってください。"

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT + lang_instruction},
        {"role": "user", "content": user_text},
    ]
    try:
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=messages,
            format="json",
            think=False,
            options={
                "num_predict": 150,
                "temperature": 0.7,
            },
        )
        raw = response.get("message", {}).get("content", "")
    except Exception as e:
        log.error("Ollama call failed: %s", e)
        return {
            "reply": "いまちょっと考えられなかったや。もう一回いってほしいな。",
            "emoji": "🤔",
            "error": str(e),
        }

    return parse_ollama_response(raw, user_text)


def extract_json(text: str):
    """Robustly extract the first JSON object from a model response."""
    text = text.strip()
    # Strip code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    # Try direct parse
    try:
        return json.loads(text)
    except Exception:
        pass
    # Find first { ... } block
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                candidate = text[start:i + 1]
                try:
                    return json.loads(candidate)
                except Exception:
                    return None
    return None


def parse_ollama_response(raw: str, user_text: str) -> dict:
    """Parse and validate the model output into {reply, emoji}."""
    data = extract_json(raw)
    result = {"reply": "", "emoji": "😊"}

    if not isinstance(data, dict):
        # Fallback: treat raw text as the reply
        result["reply"] = raw.strip() or "きいてるよ！なにかはなしてね。"
        return result

    result["reply"] = _deduplicate_text(str(data.get("reply", "")).strip()) or "きいてるよ！なにかはなしてね。"

    emoji = str(data.get("emoji", "")).strip()
    if emoji:
        result["emoji"] = emoji

    return result


def _deduplicate_text(text: str) -> str:
    """Remove repeated sentences/phrases from a reply string.

    Handles the known bug where the model repeats the same
    sentence multiple times within a single reply (e.g. "やあ！やあ！やあ！").
    Works for Japanese text.
    """
    if not text or len(text) < 5:
        return text

    sentences = re.split(r'(?<=[.!?。！？])\s*', text.strip())
    seen = set()
    unique = []
    for s in sentences:
        s_stripped = s.strip()
        if not s_stripped:
            continue
        key = re.sub(r'[^\w\s]', '', s_stripped).lower().strip()
        if key and key not in seen:
            seen.add(key)
            unique.append(s_stripped)

    if not unique:
        return text.strip()

    return ' '.join(unique)


# ---------------------------------------------------------------------------
# TTS synthesis (Japanese only, via edge-tts)
# ---------------------------------------------------------------------------
def synthesize_speech_edge(text: str, lang: str = "ja") -> bytes:
    """Generate MP3 audio bytes using edge-tts (Japanese voice)."""
    import edge_tts
    voice = TTS_VOICES.get(lang, TTS_VOICES["ja"])

    async def _run() -> bytes:
        communicate = edge_tts.Communicate(text, voice)
        chunks = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        return b"".join(chunks)

    return asyncio.run(_run())


def synthesize_speech(text: str, lang: str = "ja") -> tuple:
    """Generate speech audio. Returns (audio_bytes, mimetype).
    Japanese-only edition: always uses edge-tts with the ja-JP voice.
    """
    audio = synthesize_speech_edge(text, "ja")
    if audio:
        log.info("TTS via edge-tts: lang=ja chars=%d bytes=%d", len(text), len(audio))
    return audio, "audio/mpeg"


@app.route("/")
def index():
    """Serve the main HTML UI (the blob avatar chatbot)."""
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    """Accept user text (from iPad STT), return reply + emoji. Japanese only."""
    body = request.get_json(silent=True) or {}
    user_text = (body.get("text") or "").strip()
    # Japanese-only edition: language is always 'ja'.
    lang = "ja"
    if not user_text:
        return jsonify({"reply": "きいてるよ！なにかはなしてね。", "emoji": "👋"})

    t0 = time.time()
    result = call_ollama(user_text, lang=lang)
    result["latency"] = round(time.time() - t0, 2)
    log.info("chat: lang=%s %r -> %s (%.2fs)", lang, user_text, result["reply"], result["latency"])
    return jsonify(result)


@app.route("/api/tts", methods=["POST"])
def tts():
    """Generate speech audio on the server. Accepts {text}.
    Returns MP3 audio bytes (edge-tts, Japanese voice).
    """
    body = request.get_json(silent=True) or {}
    text = (body.get("text") or "").strip()

    if not text:
        return jsonify({"error": "TTS用のテキストが指定されていません。"}), 400

    try:
        audio, mimetype = synthesize_speech(text, "ja")
    except Exception as e:
        log.error("TTS synthesis failed: %s", e)
        return jsonify({"error": "音声の生成に失敗しました。", "detail": str(e)}), 500

    if not audio:
        return jsonify({"error": "音声が生成されませんでした。"}), 500

    log.info("tts: lang=ja chars=%d bytes=%d mime=%s", len(text), len(audio), mimetype)
    return Response(audio, mimetype=mimetype)


@app.route("/api/health")
def health():
    """Health check — also verifies Ollama connectivity."""
    ollama_ok = False
    try:
        client = ollama.Client()
        client.list()
        ollama_ok = True
    except Exception:
        pass
    return jsonify({"status": "ok", "ollama": ollama_ok, "model": OLLAMA_MODEL})


if __name__ == "__main__":
    # host=0.0.0.0 so the iPad on the same network can reach the MacBook.
    # If cert.pem and key.pem exist in the project directory, serve over HTTPS
    # (required for the Web Speech API / microphone access on iPad Safari).
    _cert_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cert.pem")
    _key_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "key.pem")
    if os.path.isfile(_cert_file) and os.path.isfile(_key_file):
        print(f"🔒 HTTPS enabled (cert: {os.path.basename(_cert_file)})")
        app.run(host="0.0.0.0", port=8080, debug=False,
                ssl_context=(_cert_file, _key_file))
    else:
        print("⚠️  No SSL cert found — serving over HTTP.")
        print("   Run `python3 generate_cert.py` to enable HTTPS (needed for mic on iPad).")
        app.run(host="0.0.0.0", port=8080, debug=False)