"""
wakeword.py — Wake-word detection from transcript text.

Scans STT transcripts for the configured wake word (default: "jarvis")
and extracts the user's command that follows it.
"""

import os
import re
import logging
from typing import Optional

from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
WAKE_WORD: str = os.getenv("WAKE_WORD", "jarvis").lower()


class WakeWordDetector:
    """Detects the wake word in a transcript and extracts the command."""

    def __init__(self, wake_word: str = WAKE_WORD) -> None:
        self._wake_word = wake_word.lower()
        # Pattern: wake word followed by optional punctuation, then the command
        self._pattern = re.compile(
            rf"\b{re.escape(self._wake_word)}\b[\s,.:!?]*(.+)",
            re.IGNORECASE | re.DOTALL,
        )

    def detect(self, transcript: str) -> Optional[str]:
        """If the wake word is present return the command portion;
        otherwise return None."""
        if not transcript:
            return None

        match = self._pattern.search(transcript)
        if match:
            command_text = match.group(1).strip()
            if command_text:
                logger.info(
                    "Wake word '%s' detected. Command: %s",
                    self._wake_word,
                    command_text,
                )
                return command_text
            logger.info("Wake word detected but no command followed.")
            return None

        logger.debug("No wake word in transcript.")
        return None

    @property
    def wake_word(self) -> str:
        return self._wake_word
