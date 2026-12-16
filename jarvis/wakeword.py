"""Wake-word listener (openWakeWord + microphone).

Optional layer: importing this module never requires the heavy dependencies;
only starting a listener does.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class WakeWordListener:
    def __init__(self, model_path: str, wake_word: str = "hey_jarvis"):
        try:
            import openwakeword
            from openwakeword.model import Model
        except ImportError as exc:
            raise RuntimeError(
                "openWakeWord is not installed. Run: pip install -r requirements-voice.txt"
            ) from exc
        self._model = Model(wakeword_models=[model_path])
        self.wake_word = wake_word

    def predict(self, frame) -> float:
        """Return the wake-word score for one audio frame."""
        return float(self._model.predict(frame))
