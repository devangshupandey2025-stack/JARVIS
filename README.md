# JARVIS 2.0 — Voice-Controlled Windows 11 OS Assistant

A modular, voice-controlled desktop assistant for **Windows 11** built with an **Electron** floating widget, a **Python / FastAPI** backend, **Sarvam AI** for speech (STT & TTS), and **Google Gemini** for natural-language-to-PowerShell command translation.

---

## Architecture Overview

```
┌─────────────────────────────┐
│   Electron Floating Widget  │  ← always-on-top, frameless, circular
│   (renderer ↔ preload IPC)  │
└────────────┬────────────────┘
             │ HTTP (localhost:8000)
┌────────────▼────────────────┐
│   Python FastAPI Backend    │
│  ┌──────┐ ┌──────┐ ┌─────┐ │
│  │ STT  │ │ TTS  │ │Wake │ │  ← Sarvam AI APIs
│  └──┬───┘ └──────┘ │Word │ │
│     │              └──┬──┘ │
│  ┌──▼──────────────────▼──┐ │
│  │    Gemini Client       │ │  ← Google Gemini API
│  └──────────┬─────────────┘ │
│  ┌──────────▼─────────────┐ │
│  │  Command Validator     │ │  ← allowed_commands.json whitelist
│  └──────────┬─────────────┘ │
│  ┌──────────▼─────────────┐ │
│  │  PowerShell Executor   │ │  ← subprocess (secure)
│  └────────────────────────┘ │
└─────────────────────────────┘
```

---

## Features (Phase 1)

| Capability | Example voice command |
|---|---|
| Open applications | *"Jarvis, open Chrome"* |
| Close applications | *"Jarvis, close Notepad"* |
| Shutdown / Restart | *"Jarvis, shutdown the computer"* |
| Volume control | *"Jarvis, mute the volume"* |
| File search | *"Jarvis, find files named report"* |

---

## Project Structure

```
JARVIS_2.0/
├── backend/
│   ├── __init__.py
│   ├── stt.py                 # Sarvam AI speech-to-text
│   ├── tts.py                 # Sarvam AI text-to-speech
│   ├── gemini_client.py       # Google Gemini NLU
│   ├── command_validator.py   # Whitelist regex validation
│   ├── powershell_executor.py # Secure subprocess execution
│   ├── wakeword.py            # Wake-word detection
│   └── allowed_commands.json  # Command whitelist patterns
├── electron/
│   ├── main.js                # Electron main process
│   ├── preload.js             # Secure IPC bridge
│   └── renderer/
│       ├── index.html         # Widget markup
│       ├── style.css          # Widget styles & animations
│       ├── renderer.js        # Frontend logic & state machine
│       └── icon.png           # Tray icon
├── main.py                    # FastAPI server entry point
├── requirements.txt           # Python dependencies
├── package.json               # Node / Electron dependencies
├── .env.template              # Environment variable template
├── .gitignore
└── README.md
```

---

## Prerequisites

- **Windows 11**
- **Python 3.10+**
- **Node.js 18+** and **npm**
- **Sarvam AI** API key — [https://www.sarvam.ai](https://www.sarvam.ai)
- **Google Gemini** API key — [https://aistudio.google.com/apikey](https://aistudio.google.com/apikey)

---

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/JARVIS_2.0.git
cd JARVIS_2.0
```

### 2. Configure environment variables

```bash
copy .env.template .env
```

Open `.env` and fill in your API keys:

```
SARVAM_API_KEY=your_sarvam_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
```

### 3. Install Python dependencies

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Install Node.js dependencies

```bash
npm install
```

---

## Running in Development Mode

You need **two terminals**:

### Terminal 1 — Start the Python backend

```bash
venv\Scripts\activate
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### Terminal 2 — Start the Electron UI

```bash
npm run dev
```

The floating circular JARVIS widget will appear in the bottom-right corner of your screen.

---

## How It Works

1. **Click** the widget to start listening.
2. **Say** *"Jarvis, \<your command\>"* — e.g., *"Jarvis, open Chrome"*.
3. Audio is recorded and sent to **Sarvam AI STT** for transcription.
4. The **wake-word detector** checks for "Jarvis" and extracts the command.
5. The extracted command goes to **Google Gemini**, which returns a strict JSON:
   ```json
   {"powershell_command": "Start-Process 'chrome'"}
   ```
6. The **command validator** checks the command against `allowed_commands.json`.
7. If valid, the **PowerShell executor** runs it securely via `subprocess`.
8. The result is spoken back via **Sarvam AI TTS**.

---

## Security Model

- **No raw command execution.** Every command must match at least one regex pattern in `backend/allowed_commands.json`.
- **Gemini is constrained** to output only `{"powershell_command": "..."}`.
- **subprocess** is called with `shell=False` and explicit `powershell.exe` path.
- **Context isolation** in Electron — the renderer has zero Node.js access.
- **Stateless** — no database, no persistent memory.

---

## Customising the Whitelist

Edit `backend/allowed_commands.json` to add or remove allowed PowerShell patterns. Each entry is a Python-compatible regex (case-insensitive):

```json
{
  "allowed_patterns": [
    "^Start-Process\\s+.+",
    "^Stop-Process\\s+.*-Name\\s+.+"
  ]
}
```

Restart the backend after changes.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Liveness check |
| `POST` | `/listen` | Record + transcribe + wake-word detect |
| `POST` | `/command` | Text → Gemini → validate → execute → TTS |
| `POST` | `/speak` | TTS only |
| `POST` | `/pipeline` | Full one-shot pipeline (listen → execute → speak) |

---

## License

MIT License
