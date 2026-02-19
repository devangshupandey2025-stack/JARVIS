"""
command_validator.py — Whitelist-based PowerShell command validation.

Loads allowed command patterns from allowed_commands.json and validates
any command Gemini produces before execution.
"""

import os
import re
import json
import logging
from typing import List

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Path to the whitelist file (beside this module)
# ---------------------------------------------------------------------------
_CONFIG_DIR = os.path.dirname(os.path.abspath(__file__))
WHITELIST_PATH = os.path.join(_CONFIG_DIR, "allowed_commands.json")


class CommandValidator:
    """Validates PowerShell commands against a whitelist of regex patterns."""

    def __init__(self, whitelist_path: str = WHITELIST_PATH) -> None:
        self._patterns: List[re.Pattern] = []
        self._load_whitelist(whitelist_path)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def is_allowed(self, command: str) -> bool:
        """Return True if *command* matches at least one whitelist pattern."""
        command_stripped = command.strip()
        for pattern in self._patterns:
            if pattern.search(command_stripped):
                logger.info("Command ALLOWED by pattern: %s", pattern.pattern)
                return True
        logger.warning("Command REJECTED – no whitelist match: %s", command_stripped)
        return False

    def reload(self, whitelist_path: str = WHITELIST_PATH) -> None:
        """Hot-reload the whitelist from disk."""
        self._patterns.clear()
        self._load_whitelist(whitelist_path)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------
    def _load_whitelist(self, path: str) -> None:
        """Read allowed_commands.json and compile regex patterns."""
        if not os.path.isfile(path):
            logger.error("Whitelist file not found: %s", path)
            return

        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            patterns: List[str] = data.get("allowed_patterns", [])
            for p in patterns:
                try:
                    self._patterns.append(re.compile(p, re.IGNORECASE))
                except re.error as exc:
                    logger.warning("Invalid regex in whitelist: %s – %s", p, exc)
            logger.info(
                "Loaded %d whitelist patterns from %s", len(self._patterns), path
            )
        except Exception as exc:
            logger.error("Failed to load whitelist: %s", exc)
