"""
main.py — FastAPI server for JARVIS 2.0 backend.

Provides REST endpoints consumed by the Electron frontend:
  POST /listen      → record + transcribe + detect wake word
  POST /command     → send text to Gemini → validate → execute
  POST /speak       → synthesize and play TTS
  GET  /health      → liveness check
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.stt import SpeechToText
from backend.tts import TextToSpeech
from backend.gemini_client import GeminiClient
from backend.command_validator import CommandValidator
from backend.powershell_executor import PowerShellExecutor
from backend.wakeword import WakeWordDetector

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Shared service instances (stateless — no DB, no persistent memory)
# ---------------------------------------------------------------------------
stt = SpeechToText()
tts = TextToSpeech()
gemini = GeminiClient()
validator = CommandValidator()
executor = PowerShellExecutor()
wake_detector = WakeWordDetector()


# ---------------------------------------------------------------------------
# App lifecycle
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    logger.info("JARVIS 2.0 backend starting …")
    yield
    logger.info("JARVIS 2.0 backend shutting down.")


app = FastAPI(
    title="JARVIS 2.0 Backend",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow Electron renderer (localhost) to call us
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

class CommandRequest(BaseModel):
    text: str  # natural-language user instruction

class SpeakRequest(BaseModel):
    text: str  # text to speak aloud

class ListenRequest(BaseModel):
    duration: float = 4.0  # seconds to record

# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    """Simple liveness probe."""
    return {"status": "ok", "service": "jarvis-backend"}


@app.post("/listen")
async def listen(req: ListenRequest):
    """Record audio from the microphone, transcribe it, and check for the
    wake word.  Returns the full transcript and, if the wake word was
    detected, the extracted command text."""
    transcript = await stt.listen_once(duration=req.duration)
    if transcript is None:
        return {
            "transcript": None,
            "wake_word_detected": False,
            "command_text": None,
        }

    command_text = wake_detector.detect(transcript)
    return {
        "transcript": transcript,
        "wake_word_detected": command_text is not None,
        "command_text": command_text,
    }


@app.post("/command")
async def run_command(req: CommandRequest):
    """Full pipeline: text → Gemini → (optionally validate + execute) → TTS."""
    user_text = req.text.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Empty command text.")

    # 1. Get conversational response (+ optional command) from Gemini
    result = await gemini.get_response(user_text)
    reply = result["reply"]
    ps_command = result["powershell_command"]

    # 2. If there's a system command, validate and execute
    exec_success = True
    exec_output = None
    if ps_command:
        if not validator.is_allowed(ps_command):
            reply = "Command not permitted."
        else:
            success, output = executor.execute(ps_command)
            exec_success = success
            exec_output = output
            if not success:
                reply += f" However, the command failed: {output[:150]}"

    # 3. Speak the reply
    await tts.speak(reply)

    return {
        "success": exec_success,
        "reply": reply,
        "command": ps_command,
        "output": exec_output[:500] if exec_output else None,
    }


@app.post("/speak")
async def speak(req: SpeakRequest):
    """Synthesize and play the given text."""
    ok = await tts.speak(req.text)
    return {"success": ok}


@app.post("/pipeline")
async def full_pipeline(req: ListenRequest):
    """One-shot: listen → wake-word → Gemini → validate → execute → speak.
    This is the primary endpoint the Electron UI calls in a loop."""
    # Record & transcribe
    transcript = await stt.listen_once(duration=req.duration)
    if transcript is None:
        return {"phase": "stt", "success": False, "reply": "Could not hear anything."}

    # Wake-word check
    command_text = wake_detector.detect(transcript)
    if command_text is None:
        return {
            "phase": "wakeword",
            "success": False,
            "transcript": transcript,
            "reply": "No wake word detected.",
        }

    # Gemini — get conversational reply + optional command
    result = await gemini.get_response(command_text)
    reply = result["reply"]
    ps_command = result["powershell_command"]

    # If there's a system command, validate and execute
    exec_success = True
    exec_output = None
    if ps_command:
        if not validator.is_allowed(ps_command):
            reply = "Command not permitted."
        else:
            success, output = executor.execute(ps_command)
            exec_success = success
            exec_output = output
            if not success:
                reply += f" However, the command failed: {output[:150]}"

    # Speak the conversational reply
    await tts.speak(reply)
    return {
        "phase": "responded",
        "success": exec_success,
        "transcript": transcript,
        "command_text": command_text,
        "command": ps_command,
        "output": exec_output[:500] if exec_output else None,
        "reply": reply,
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
