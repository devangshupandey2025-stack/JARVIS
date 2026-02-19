"""
gemini_client.py — Gemini API integration for natural language understanding.

Sends user transcripts to Google Gemini and expects a JSON response
containing a conversational reply and an optional PowerShell command.
"""

import os
import json
import logging
from typing import Optional, Dict, Any, Dict, Any

import httpx
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview")
GEMINI_API_URL: str = (
    f"https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
)

# ---------------------------------------------------------------------------
# System prompt: conversational JARVIS with optional system commands
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """You are JARVIS, a friendly and intelligent Windows 11 voice assistant.
You talk naturally and conversationally with the user, like a helpful AI companion.

RULES:
1. ALWAYS respond with a valid JSON object in this exact format:
   {"reply": "<your natural language response>", "powershell_command": "<command or null>"}
2. The "reply" field is MANDATORY — this is what you say to the user. Be friendly, concise, and helpful.
3. The "powershell_command" field is OPTIONAL:
   - If the user asks you to DO something on the computer (open app, close app, shutdown, search files, volume, etc.), include the PowerShell command.
   - If the user is just chatting, asking a question, or making conversation, set it to null.
4. No markdown, no extra text outside the JSON — ONLY the JSON object.
5. Keep replies short and natural (1-2 sentences). You're a voice assistant, not a text wall.

PowerShell command rules (when applicable):
- For opening apps: Start-Process
- For closing apps: Stop-Process -Name <process> -Force
- For shutdown: Stop-Computer -Force
- For restart: Restart-Computer -Force
- For volume control: use PowerShell audio commands or nircmd
- For file search: Get-ChildItem -Recurse -Filter

Examples:

User: "Open Chrome"
{"reply": "Opening Chrome for you!", "powershell_command": "Start-Process 'chrome'"}

User: "Close Notepad"
{"reply": "Closing Notepad now.", "powershell_command": "Stop-Process -Name 'notepad' -Force"}

User: "What's the weather like?"
{"reply": "I'm a local assistant so I can't check the weather, but you could ask me to open a browser for that!", "powershell_command": null}

User: "How are you?"
{"reply": "I'm doing great, thanks for asking! How can I help you today?", "powershell_command": null}

User: "Shutdown the computer"
{"reply": "Shutting down your computer now. See you later!", "powershell_command": "Stop-Computer -Force"}

User: "Search for files named report"
{"reply": "Searching for files named report on your system.", "powershell_command": "Get-ChildItem -Path C:\\\\ -Recurse -Filter '*report*' -ErrorAction SilentlyContinue | Select-Object -First 20 FullName"}

User: "Tell me a joke"
{"reply": "Why do programmers prefer dark mode? Because light attracts bugs!", "powershell_command": null}
"""


class GeminiClient:
    """Communicates with Google Gemini for conversational AI + optional system commands."""

    def __init__(self) -> None:
        if not GEMINI_API_KEY:
            logger.warning("GEMINI_API_KEY is not set – Gemini calls will fail.")

    async def get_response(self, user_text: str) -> Dict[str, Any]:
        """Send *user_text* to Gemini and return a dict with:
           - 'reply': str  (natural language response to speak)
           - 'powershell_command': str | None  (system command, if any)
        Returns a fallback dict on error."""
        fallback = {"reply": "Sorry, I could not process that request.", "powershell_command": None}

        if not GEMINI_API_KEY:
            logger.error("Missing GEMINI_API_KEY.")
            return fallback

        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": SYSTEM_PROMPT + "\n\nUser: " + user_text}],
                }
            ],
            "generationConfig": {
                "temperature": 0.7,
                "maxOutputTokens": 512,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(GEMINI_API_URL, json=payload)
                resp.raise_for_status()
                data = resp.json()

                # Extract text from Gemini response
                candidates = data.get("candidates", [])
                if not candidates:
                    logger.warning("Gemini returned no candidates.")
                    return fallback

                raw_text: str = (
                    candidates[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
                )
                logger.info("Gemini raw response: %s", raw_text)

                # Parse the expected JSON
                parsed = self._extract_json(raw_text)
                if parsed is None:
                    # If JSON parsing fails, treat the raw text as a reply
                    return {"reply": raw_text[:300], "powershell_command": None}

                reply = parsed.get("reply", "")
                cmd = parsed.get("powershell_command")

                # Normalise null / "null" / empty / "UNSUPPORTED"
                if cmd in (None, "null", "", "UNSUPPORTED"):
                    cmd = None

                if not reply:
                    reply = "Done." if cmd else "I'm not sure what to say."

                return {"reply": reply, "powershell_command": cmd}

        except httpx.HTTPStatusError as exc:
            logger.error("Gemini HTTP error: %s – %s", exc.response.status_code, exc.response.text)
        except Exception as exc:
            logger.error("Gemini error: %s", exc)
        return fallback

    # Keep backward compat (returns command only)
    async def get_command(self, user_text: str) -> Optional[str]:
        """Legacy helper — returns just the powershell_command or None."""
        result = await self.get_response(user_text)
        return result.get("powershell_command")

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_json(text: str) -> Optional[dict]:
        """Attempt to pull a JSON object out of the model's response,
        tolerating minor formatting issues."""
        # Strip markdown code fences if present
        cleaned = text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            lines = [l for l in lines if not l.strip().startswith("```")]
            cleaned = "\n".join(lines).strip()

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            # Try to find JSON within the text
            start = cleaned.find("{")
            end = cleaned.rfind("}") + 1
            if start != -1 and end > start:
                try:
                    return json.loads(cleaned[start:end])
                except json.JSONDecodeError:
                    pass
        logger.warning("Could not parse Gemini response as JSON: %s", text)
        return None
