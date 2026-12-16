"""Footage inventory and optional transcription.

The agent cannot watch video. This module helps with the parts that are
mechanical: listing recorded clips, reading their metadata, and transcribing
commentary so segments can be located and described. Gameplay recognition
itself still requires either your own clip labels or a separate vision model.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}


@dataclass
class Clip:
    path: str
    size_bytes: int
    duration_seconds: float | None = None
    transcript: str | None = None


def inventory(directory: str) -> list[Clip]:
    """List video files in a directory with size and (best-effort) duration."""
    root = Path(directory)
    if not root.is_dir():
        raise ValueError(f"Not a directory: {directory}")
    clips: list[Clip] = []
    for path in sorted(root.iterdir()):
        if not path.is_file() or path.suffix.lower() not in VIDEO_SUFFIXES:
            continue
        clips.append(
            Clip(
                path=str(path),
                size_bytes=path.stat().st_size,
                duration_seconds=_probe_duration(path),
            )
        )
    return clips


def _probe_duration(path: Path) -> float | None:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return float(result.stdout.strip())
    except (ValueError, subprocess.SubprocessError):
        return None


def transcribe_clip(path: str, model_size: str = "base") -> str:
    """Transcribe a clip's audio locally; requires faster-whisper."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper is not installed. Run: pip install -r requirements-voice.txt"
        ) from exc
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _info = model.transcribe(path, vad_filter=True)
    return " ".join(segment.text.strip() for segment in segments).strip()
