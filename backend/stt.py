"""
stt.py — Speech-to-Text module using Sarvam AI API.

Provides continuous microphone streaming and transcription
via Sarvam AI's speech recognition endpoint.
"""

import os
import io
import wave
import tempfile
import logging
from typing import Optional

import httpx
import sounddevice as sd
import numpy as np
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SARVAM_API_KEY: str = os.getenv("SARVAM_API_KEY", "")
SARVAM_STT_URL: str = os.getenv(
    "SARVAM_STT_URL",
    "https://api.sarvam.ai/speech-to-text-translate",
)
SAMPLE_RATE: int = 16000       # 16 kHz mono
CHANNELS: int = 1
DTYPE: str = "int16"
CHUNK_DURATION: float = 4.0    # seconds per chunk sent for transcription


class SpeechToText:
    """Handles microphone capture and Sarvam AI transcription."""

    def __init__(self) -> None:
        if not SARVAM_API_KEY:
            logger.warning("SARVAM_API_KEY is not set – STT calls will fail.")
        self._recording: bool = False

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------
    def record_chunk(self, duration: float = CHUNK_DURATION) -> bytes:
        """Record *duration* seconds of audio from the default mic and
        return raw WAV bytes."""
        frames = sd.rec(
            int(duration * SAMPLE_RATE),
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype=DTYPE,
        )
        sd.wait()
        return self._numpy_to_wav_bytes(frames)

    async def transcribe(self, wav_bytes: bytes) -> Optional[str]:
        """Send WAV audio to Sarvam AI and return the transcript string."""
        if not SARVAM_API_KEY:
            logger.error("Missing SARVAM_API_KEY.")
            return None

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                files = {
                    "file": ("audio.wav", wav_bytes, "audio/wav"),
                }
                data = {
                    "model": "saaras:v3",
                    "with_timestamps": "false",
                }
                headers = {"api-subscription-key": SARVAM_API_KEY}
                response = await client.post(
                    SARVAM_STT_URL,
                    headers=headers,
                    files=files,
                    data=data,
                )
                response.raise_for_status()
                result = response.json()
                transcript = result.get("transcript", "")
                logger.info("Transcript: %s", transcript)
                return transcript
        except httpx.HTTPStatusError as exc:
            logger.error("Sarvam STT HTTP error: %s – %s", exc.response.status_code, exc.response.text)
        except Exception as exc:
            logger.error("Sarvam STT error: %s", exc)
        return None

    # ------------------------------------------------------------------
    # Continuous listening loop (used by the FastAPI endpoint)
    # ------------------------------------------------------------------
    async def listen_once(self, duration: float = CHUNK_DURATION) -> Optional[str]:
        """Convenience: record one chunk and return transcript."""
        wav_bytes = self.record_chunk(duration)
        return await self.transcribe(wav_bytes)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------
    @staticmethod
    def _numpy_to_wav_bytes(frames: np.ndarray) -> bytes:
        """Convert a NumPy int16 array to in-memory WAV bytes."""
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)  # int16 → 2 bytes
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(frames.tobytes())
        return buf.getvalue()
