"""Local speech-to-text via Faster-Whisper.

Kept optional: the command core is testable and usable without a microphone.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def transcribe(audio_path: str, model_size: str = "base", language: str | None = None) -> str:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper is not installed. Run: pip install -r requirements-voice.txt"
        ) from exc

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _info = model.transcribe(audio_path, language=language, vad_filter=True)
    return " ".join(segment.text.strip() for segment in segments).strip()
