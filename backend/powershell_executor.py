"""
powershell_executor.py — Secure PowerShell command execution.

Runs validated PowerShell commands via subprocess with strict safety
controls. Commands MUST pass the CommandValidator before reaching here.
"""

import subprocess
import logging
from typing import Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Safety constants
# ---------------------------------------------------------------------------
POWERSHELL_EXE = "powershell.exe"
EXECUTION_TIMEOUT = 30  # seconds


class PowerShellExecutor:
    """Execute pre-validated PowerShell commands securely."""

    def execute(self, command: str) -> Tuple[bool, str]:
        """Run *command* in PowerShell and return (success, output).

        The caller is responsible for validating the command before
        invoking this method. This is the LAST line of defence.
        """
        if not command or not command.strip():
            return False, "Empty command."

        try:
            logger.info("Executing PowerShell: %s", command)
            result = subprocess.run(
                [
                    POWERSHELL_EXE,
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy", "Bypass",
                    "-Command", command,
                ],
                capture_output=True,
                text=True,
                timeout=EXECUTION_TIMEOUT,
                # Do NOT use shell=True — we specify the executable directly
                shell=False,
            )

            stdout = result.stdout.strip()
            stderr = result.stderr.strip()

            if result.returncode == 0:
                logger.info("Command succeeded. stdout=%s", stdout[:500])
                return True, stdout if stdout else "Command executed successfully."
            else:
                logger.warning(
                    "Command failed (rc=%d). stderr=%s", result.returncode, stderr[:500]
                )
                return False, stderr if stderr else f"Command exited with code {result.returncode}."

        except subprocess.TimeoutExpired:
            logger.error("Command timed out after %ds: %s", EXECUTION_TIMEOUT, command)
            return False, "Command timed out."
        except FileNotFoundError:
            logger.error("powershell.exe not found.")
            return False, "PowerShell executable not found."
        except Exception as exc:
            logger.error("Execution error: %s", exc)
            return False, f"Execution error: {exc}"
