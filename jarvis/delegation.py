"""Shared response type for delegated specialist work."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DelegatedResponse:
    """Uniform result returned by any specialist."""

    text: str
    ok: bool
    executed: bool
    specialist: str
    intent: str
    sources: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    spoken: str = ""
