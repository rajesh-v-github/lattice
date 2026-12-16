"""Runtime configuration and local paths."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _default_home() -> Path:
    override = os.environ.get("JARVIS_HOME")
    return Path(override) if override else Path.home() / ".jarvis"


@dataclass
class Config:
    """Paths and switches for one session."""

    home: Path = field(default_factory=_default_home)
    audit_path: Path = field(default_factory=lambda: _default_home() / "audit.jsonl")
    speak: bool = True
    assume_yes: bool = False
    wake_word: str = "hey_jarvis"
    stt_model: str = "base"

    def ensure_dirs(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
