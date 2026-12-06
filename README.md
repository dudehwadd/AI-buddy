# AI Buddy 🫧

A friendly, voice-driven AI chatbot for a young child (ages 5–8).
The child talks to a cute amoeba-like blob avatar on an iPad; the blob
replies in English or Japanese, spawns tappable emoji objects, and changes
the background scene — all powered by a local LLM on the parent's MacBook.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│  iPad (Safari)                                                   │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  HTML / CSS / JS  (templates/index.html)                  │  │
│  │  • Web Speech API  → Speech-to-Text (EN / JA)             │  │
│  │  • Blob avatar, emoji objects, theme backgrounds          │  │
│  │  • Audio playback (server-generated TTS)                  │  │
│  └────────────────────────────────────────────────────────────┘  │
│         │  POST /api/chat  {text: "banana"}                     │
│         │  POST /api/tts   {text: "Yum!", lang: "en-US"}       │
│         │  GET  /api/health                                     │
└─────────┼────────────────────────────────────────────────────────┘
          │  Wi-Fi (same subnet)
┌─────────┼────────────────────────────────────────────────────────┐
│  MacBook Pro                                                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  Flask  (app.py)  — HTTPS, port 8080, host 0.0.0.0        │  │
│  │  • Serves the HTML UI                                      │  │
│  │  • POST /api/chat  → calls Ollama, returns {reply, emoji}  │  │
│  │  • POST /api/tts   → piper-tts (EN) / edge-tts (JA)       │  │
│  │  • GET  /api/health → checks Ollama connectivity           │  │
│  └────────────────────────────────────────────────────────────┘  │
│         │  POST http://localhost:11434/api/chat                  │
│  ┌──────┴─────────────────────────────────────────────────────┐  │
│  │  Ollama  — model: bonsai-2:9b                              │  │
│  │  • Generates reply + emoji (JSON)                          │  │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

**Division of labour**

| Concern | Where |
|---|---|
| Speech-to-Text (STT) | iPad — Web Speech API (`SpeechRecognition`) |
| Text-to-Speech (TTS) | MacBook — piper-tts (English) / edge-tts (Japanese) |
| LLM text generation | MacBook — Ollama (`bonsai-2:9b`) |
| UI rendering, avatar, objects | iPad — HTML/CSS/JS |
| HTTP(S) server | MacBook — Flask (HTTPS, port 8080) |

---

## Features

- 🎤 **Voice input** in **English** or **Japanese** (top-right selector).
  One tap of the mic records for 5 seconds, then auto-stops and sends.
- 🫧 **Morphing blob avatar** that bounces, blinks, and reacts to the child.
- 🍌 Say *"banana"* → a tappable 🍌 appears; tap it and the blob **eats** it.
- 🚀 Say *"in space"* → the background becomes outer space with stars and planets.
- 🎈 Other objects: ball ⚽, star ⭐, fish 🐟, balloon 🎈, butterfly 🦋,
  rocket 🚀, rainbow 🌈, sun ☀️, moon 🌙.
- 🏖️ Other themes: beach, night, default.
- 🗣️ **Server-side TTS** — English uses piper-tts (fast local ONNX),
  Japanese uses edge-tts (cloud neural voice `ja-JP-NanamiNeural`).
- 🤖 **Idle mode** — after 20–40 s of silence the avatar waves, spawns a
  surprise emoji, or chats to keep the child engaged.
- 📝 **Text input** fallback — type a message if the mic is unavailable.

---

## Prerequisites

| Component | Version | Notes |
|---|---|---|
| macOS | 12+ | MacBook Pro |
| Python | 3.9+ | `python3 --version` |
| Ollama | latest | `brew install ollama` or download from ollama.com |
| Ollama model | `bonsai-2:9b` | ~5 GB download |
| iPadOS | 15+ | Safari (required for Web Speech API) |
| Wi-Fi | — | iPad and MacBook on the **same** network |

---

## Setup — MacBook Pro

### 1. Install Ollama

```bash
# Option A: Homebrew
brew install ollama

# Option B: download the .dmg from https://ollama.com/download

# Start the Ollama service (runs in the background)
ollama serve &

# Pull the model (one-time, ~5 GB)
ollama pull bonsai-2:9b

# Verify
ollama list
# NAME            SIZE    MODIFIED
# bonsai-2:9b     5 GB    ...
```

> **Tip:** If you have less than 16 GB RAM, consider a smaller model
> and update `OLLAMA_MODEL` in `app.py` (line 55).

### 2. Install Python dependencies

```bash
cd ./output/AI-buddy
python3 -m venv .venv          # optional but recommended
source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` contains:
```
flask>=3.0
requests>=2.31
numpy>=1.24
piper-tts>=1.2
edge-tts>=6.1
```

> **Note:** `piper-tts` requires the ONNX model file at
> `voices/en_US-lessac-medium.onnx` (63 MB) and its config
> `voices/en_US-lessac-medium.onnx.json`. These are included in the
> project directory. If missing, download from
> [HuggingFace](https://huggingface.co/rhasspy/piper-voices).

### 3. Generate the SSL certificate (one-time)

The Web Speech API (microphone) requires a **secure context** (HTTPS or
`localhost`). Since the iPad connects over Wi-Fi, we need a self-signed
certificate.

```bash
# Auto-detects your local IP and creates cert.pem + key.pem
python3 generate_cert.py
```

> `start.sh` does this automatically if the cert files are missing,
> so you can skip this step and just run `./start.sh`.

### 4. Start the server

```bash
# Option A: helper script (installs deps + auto-generates cert if missing)
./start.sh

# Option B: skip SSL (HTTP only — mic will NOT work on iPad)
./start.sh --no-ssl

# Option C: force-regenerate the cert, then start
./start.sh --regen-cert

# Option D: direct (cert must already exist for HTTPS)
python3 app.py
```

You should see:
```
🔒 SSL certificate found — HTTPS will be enabled.
🚀 Starting AI Buddy on https://0.0.0.0:8080
 * Serving Flask app 'app'
 * Running on https://0.0.0.0:8080
```

### 5. Verify the backend

```bash
# Health check (also confirms Ollama is reachable)
# -k skips self-signed cert verification (expected for local dev)
curl -k https://localhost:8080/api/health
# Expected: {"model":"bonsai-2:9b","ollama":true,"status":"ok"}

# Quick chat test
curl -k -X POST https://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"text":"banana"}'
# Expected: {"reply":"Yum! A banana!","emoji":"🍌","latency":2.3}

# TTS test (English — piper-tts)
curl -k -X POST https://localhost:8080/api/tts \
  -H "Content-Type: application/json" \
  -d '{"text":"Hello there!","lang":"en-US"}' \
  -o test_en.wav
# Produces a WAV file

# TTS test (Japanese — edge-tts)
curl -k -X POST https://localhost:8080/api/tts \
  -H "Content-Type: application/json" \
  -d '{"text":"こんにちは！","lang":"ja-JP"}' \
  -o test_ja.mp3
# Produces an MP3 file
```

### 6. Find your MacBook's local IP

```bash
# Terminal
ipconfig getifaddr en0
# e.g. 192.168.1.20
```

> If you use `en1` (Thunderbolt bridge) or another interface, adjust accordingly.
> You can also check **System Settings → Network → Wi-Fi → Status**.

---

## Use — iPad

1. **Same Wi-Fi.** Make sure the iPad is connected to the same network as the MacBook.
2. **Open Safari** on the iPad.
3. **Navigate** to `https://<macbook-ip>:8080`
   (e.g. `https://192.168.1.20:8080`).
4. **Trust the certificate** (one-time):
   - Safari will show a **"This Connection Is Not Private"** warning.
   - Tap **"Show Details"** → **"Visit This Site"**.
   - If that option is greyed out, go to
     **iPad Settings → General → About → Certificate Trust Settings**
     and toggle on the self-signed cert.
   - Reload the page in Safari.
5. **Tap 🎤 Talk** — the mic records for **5 seconds** automatically,
   then transcribes and sends to the backend. The mic icon resets to 🎤 Talk.
6. **Tap the blob** to get a greeting.
7. **Tap spawned objects** (e.g. 🍌) to make the blob eat them.
8. **Switch language** with the top-right selector (🇺🇸 EN / 🇯🇵 日本語).

> **Safari is required.** The Web Speech API (`SpeechRecognition`) is only
> available in Safari on iPadOS. Chrome/Firefox on iPad do not support it.

> **HTTPS is required for the microphone.** The Web Speech API only works in
> a secure context. The self-signed certificate generated by `generate_cert.py`
> satisfies this requirement. You only need to trust it once per iPad.

---

## API Reference

### `GET /`
Serves the HTML UI (`templates/index.html`).

### `POST /api/chat`
**Request body**
```json
{ "text": "banana" }
```

**Response**
```json
{
  "reply": "Yum! A banana!",
  "emoji": "🍌",
  "latency": 2.3
}
```

| Field | Type | Description |
|---|---|---|
| `reply` | `string` | The blob's spoken/text reply (1–2 sentences). |
| `emoji` | `string` | A single emoji representing the mood/topic. |
| `latency` | `number` | Seconds the Ollama call took. |

### `POST /api/tts`
**Request body**
```json
{ "text": "こんにちは！", "lang": "ja-JP" }
```

| Field | Type | Description |
|---|---|---|
| `text` | `string` | Text to synthesize. |
| `lang` | `string` | BCP-47 language tag: `en-US` or `ja-JP`. |

**Response:** Audio bytes (WAV for English via piper-tts, MP3 for Japanese via edge-tts).

| Language | Engine | Voice | Format |
|---|---|---|---|
| English (`en-US`) | piper-tts (local ONNX) | en_US-lessac-medium | WAV |
| Japanese (`ja-JP`) | edge-tts (cloud) | ja-JP-NanamiNeural | MP3 |

> **Language normalization:** The backend normalizes BCP-47 tags to 2-letter
> codes (`ja-JP` → `ja`, `en-US` → `en`) before looking up the voice.
> This ensures Japanese text is never read by the English piper model.

### `GET /api/health`
**Response**
```json
{ "status": "ok", "ollama": true, "model": "bonsai-2:9b" }
```

---

## Project Structure

```
AI-buddy/
├── app.py                  # Flask backend (routes, Ollama call, TTS, JSON parsing)
├── requirements.txt        # Python deps (flask, numpy, piper-tts, edge-tts)
├── start.sh                # One-liner launcher (installs deps + auto-cert + runs app)
├── generate_cert.py        # Self-signed SSL cert generator (openssl)
├── cert.pem                # SSL certificate (generated)
├── key.pem                 # SSL private key (generated)
├── README.md               # This file
├── templates/
│   └── index.html          # Full UI: HTML + CSS + JS (single-file frontend)
└── voices/
    ├── en_US-lessac-medium.onnx        # Piper TTS model (63 MB)
    └── en_US-lessac-medium.onnx.json   # Piper TTS config
```

> The **active** frontend is `templates/index.html` (served by Flask's
> `render_template`).

---

## Troubleshooting

### iPad can't reach the server

| Symptom | Cause | Fix |
|---|---|---|
| `This page can't be loaded` | Wrong IP or port | Double-check `ipconfig getifaddr en0` and use `:8080`. |
| `This page can't be loaded` | Different Wi-Fi networks | Put both devices on the same SSID. |
| `This page can't be loaded` | macOS firewall blocking | **System Settings → Network → Firewall → Allow incoming connections** (or add Python to the allow list). |
| Works on MacBook, not iPad | Server bound to `127.0.0.1` | `app.py` uses `host="0.0.0.0"` — confirm you're running the right file. |

### Ollama not responding

| Symptom | Cause | Fix |
|---|---|---|
| `/api/health` shows `"ollama": false` | Ollama service not running | `ollama serve &` (or check `brew services list`). |
| `/api/chat` returns a fallback message | Model not pulled | `ollama pull bonsai-2:9b` |
| Very slow responses (>30 s) | Model too large for RAM | Use a smaller model and update `OLLAMA_MODEL` in `app.py`. |
| `Connection refused` on port 11434 | Ollama crashed | `killall ollama && ollama serve &` |

### Speech-to-Text not working on iPad

| Symptom | Cause | Fix |
|---|---|---|
| "Speech not supported in this browser" | Using Chrome/Firefox | **Use Safari.** Web Speech API is Safari-only on iPadOS. |
| Mic button does nothing | Microphone permission denied | **Safari → Settings → Safari → Microphone → Allow** for the site. |
| Transcription is in the wrong language | Language selector mismatch | Switch the top-right selector to match the language you're speaking. |
| No audio output (TTS) | iPad mute switch or low volume | Check the **mute switch** (top-right of iPad) and volume buttons. |

### Japanese TTS reads letters instead of words

| Symptom | Cause | Fix |
|---|---|---|
| "Japanese letter Japanese letter..." | English piper model reading Japanese chars | Ensure `lang` is sent as `ja-JP` from the frontend. The backend normalizes to `ja` and routes to edge-tts with `ja-JP-NanamiNeural`. |
| Still wrong after fix | edge-tts not installed | `pip install edge-tts` |

### CORS / mixed-content issues

The frontend and backend are served from the **same origin** (Flask serves
both the HTML and the API), so there should be **no CORS issues**. If you
ever split them onto different ports/hosts, add a CORS header in `app.py`:

```python
from flask_cors import CORS
CORS(app)
```

### Blob doesn't react / objects don't appear

- Open **Safari → Develop → iPad → Console** (enable Develop in
  **iPad Settings → Safari → Advanced → Web Inspector**).
- Make sure the backend is running: `curl -k https://localhost:8080/api/health`.
- Check the Flask terminal for errors (e.g. Ollama timeout).

### Port 8080 already in use

```bash
# Find what's using port 8080
lsof -i :8080

# Kill it, or change the port in app.py (last line)
# app.run(host="0.0.0.0", port=8081, debug=False)
```

### Piper TTS not loading

| Symptom | Cause | Fix |
|---|---|---|
| "Piper TTS not available" in logs | ONNX model file missing | Ensure `voices/en_US-lessac-medium.onnx` exists (63 MB). |
| "Piper TTS not available" in logs | piper-tts not installed | `pip install piper-tts` |
| Slow first TTS call | Model loading on first request | Expected — subsequent calls are fast (model cached in memory). |

---

## Customisation

| What | Where |
|---|---|
| Change the LLM model | `OLLAMA_MODEL` in `app.py` (line 55) |
| Add a new spawnable object | `OBJ_EMOJI` in `index.html` |
| Add a new background theme | CSS class `.theme-<name>` + JS in `setTheme()` in `index.html` |
| Change the system prompt / personality | `SYSTEM_PROMPT` in `app.py` |
| Adjust idle behaviour | `IDLE_ACTIONS` array in `index.html` |
| Change the blob's colours | CSS variables `--blob-1/2/3` in `index.html` |
| Change TTS voices | `TTS_VOICES` dict in `app.py` (line 61) |
| Change mic recording duration | `setTimeout(..., 5000)` in `toggleMic()` in `index.html` (line 435) |

---

## License

MIT
