"""
tts.py — Text-to-Speech module using Sarvam AI API.

Converts text responses into audio and plays them through speakers.
Uses the streaming endpoint for lower latency.
"""

import os
import io
import logging
from typing import Optional

import httpx
import sounddevice as sd
import soundfile as sf
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SARVAM_API_KEY: str = os.getenv("SARVAM_API_KEY", "")
SARVAM_TTS_URL: str = os.getenv(
    "SARVAM_TTS_URL",
    "https://api.sarvam.ai/text-to-speech/stream",
)


class TextToSpeech:
    """Handles Sarvam AI text-to-speech synthesis and audio playback."""

    def __init__(self) -> None:
        if not SARVAM_API_KEY:
            logger.warning("SARVAM_API_KEY is not set – TTS calls will fail.")

    async def synthesize(self, text: str) -> Optional[bytes]:
        """Send text to Sarvam TTS streaming endpoint and return MP3 bytes."""
        if not SARVAM_API_KEY:
            logger.error("Missing SARVAM_API_KEY.")
            return None

        try:
            payload = {
                "text": text,
                "target_language_code": "en-IN",
                "speaker": "shubh",
                "model": "bulbul:v3",
                "pace": 1.1,
                "speech_sample_rate": 22050,
                "output_audio_codec": "mp3",
                "enable_preprocessing": True,
            }
            headers = {
                "api-subscription-key": SARVAM_API_KEY,
                "Content-Type": "application/json",
            }

            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    SARVAM_TTS_URL, json=payload, headers=headers
                )
                response.raise_for_status()

                # Streaming endpoint returns raw audio bytes directly
                audio_bytes = response.content
                if audio_bytes:
                    logger.info("TTS synthesis OK – %d bytes", len(audio_bytes))
                    return audio_bytes
                else:
                    logger.warning("TTS returned no audio.")
                    return None

        except httpx.HTTPStatusError as exc:
            logger.error("Sarvam TTS HTTP error: %s – %s", exc.response.status_code, exc.response.text)
        except Exception as exc:
            logger.error("Sarvam TTS error: %s", exc)
        return None

    async def speak(self, text: str) -> bool:
        """Synthesize *text* and play it through the default speaker.
        Returns True on success."""
        audio_bytes = await self.synthesize(text)
        if audio_bytes is None:
            return False
        try:
            data, sample_rate = sf.read(io.BytesIO(audio_bytes), dtype="float32")
            sd.play(data, samplerate=sample_rate)
            sd.wait()
            logger.info("Playback complete.")
            return True
        except Exception as exc:
            logger.error("Audio playback error: %s", exc)
            return False
