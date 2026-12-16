"""Append-only audit trail: one JSON object per line."""

from __future__ import annotations

import json
import time
from pathlib import Path


class AuditLog:
    """Records every command, decision, and action outcome."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def append(self, **event: object) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        record = {"ts": round(time.time(), 3), **event}
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
