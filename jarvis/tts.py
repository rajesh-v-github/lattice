"""Text-to-speech wrapper.

Defaults to the Windows system voice via SAPI (pyttsx3). Any failure is
non-fatal: the assistant logs it and continues with text-only responses.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def speak(text: str, enabled: bool = True) -> bool:
    if not enabled or not text:
        return False
    try:
        import pyttsx3  # optional dependency
    except ImportError:
        logger.debug("pyttsx3 not installed; skipping speech output")
        return False
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        return True
    except Exception as exc:  # audio device issues, etc.
        logger.warning("Speech output failed: %s", exc)
        return False
