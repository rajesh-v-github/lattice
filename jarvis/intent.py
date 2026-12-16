"""Deterministic intent parsing.

The rule layer handles the high-frequency, safety-sensitive commands without a
model call: it is fast, predictable, and easy to audit. Anything the rules do
not recognize can be routed to a model later without changing this layer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .apps import resolve_app

_TIMER = re.compile(
    r"\b(?:set\s+)?(?:a\s+)?timer\s+(?:for\s+)?(\d+)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?)\b"
)
_VOL_SET = re.compile(r"\b(?:set\s+)?(?:the\s+)?volume\s+(?:to\s+)?(\d{1,3})\s*(?:%|percent)?\b")
_VOL_UP = re.compile(r"\b(?:volume|sound|it)\b[^.]*\b(up|higher|louder)\b|\bturn\s+(?:it\s+)?up\b|\blouder\b")
_VOL_DOWN = re.compile(r"\b(?:volume|sound|it)\b[^.]*\b(down|lower|quieter)\b|\bturn\s+(?:it\s+)?down\b|\bquieter\b")
_MUTE = re.compile(r"\bmute\b|\bsilence\b")
_UNMUTE = re.compile(r"\bunmute\b|\bun-?mute\b")

_PLAY = re.compile(r"\bplay\b|\bresume\b")
_PAUSE = re.compile(r"\bpause\b|\bstop\s+(?:the\s+)?(?:music|playback)\b")
_NEXT = re.compile(r"\bnext\s+(?:song|track|video)\b|\bskip\b")
_PREV = re.compile(r"\b(?:previous|prev|last)\s+(?:song|track)\b|\bback\s+(?:song|track)\b")

_LOCK = re.compile(r"\block\s+(?:the\s+)?(?:screen|computer|laptop)\b")

_LAUNCH = re.compile(r"\b(?:open|launch|start|run)\b")

_BATTERY = re.compile(r"\bbattery\b|\bpower\s+(?:level|status)\b")
_DISK = re.compile(r"\bdisk\b|\bstorage\b|\b(?:free\s+)?space\b")
_MEMORY = re.compile(r"\bmemory\b|\bram\b")
_CPU = re.compile(r"\bcpu\b|\bprocessor\b|\bload\b")
_HEALTH = re.compile(r"\bhow\s+(?:is|are)\s+(?:my\s+)?(?:laptop|pc|computer|system)\b|\bsystem\s+health\b|\bhealth\s+check\b")

_SECONDS = {"second": 1, "sec": 1, "minute": 60, "min": 60, "hour": 3600, "hr": 3600}


@dataclass(frozen=True)
class Intent:
    action: str
    args: dict = field(default_factory=dict)
    source: str = "rule"
    raw: str = ""


def _timer_seconds(number: str, unit: str) -> int:
    # The regex captures plurals ("minutes"); the lookup table is singular.
    return int(number) * _SECONDS.get(unit.rstrip("s"), 1)


def parse(text: str) -> Intent:
    """Map a spoken/text command to an intent. Order matters: timers and
    help are checked before generic media verbs ("stop the timer" vs
    "stop the music")."""
    raw = text or ""
    t = " ".join(raw.lower().strip().split())

    if t in {"help", "what can you do", "commands"}:
        return Intent("help", raw=raw)

    m = _TIMER.search(t)
    if m:
        return Intent("timer", {"seconds": _timer_seconds(m.group(1), m.group(2))}, raw=raw)

    if _LOCK.search(t):
        return Intent("lock_screen", raw=raw)

    m = _VOL_SET.search(t)
    if m:
        return Intent("volume_set", {"level": max(0, min(100, int(m.group(1))))}, raw=raw)

    if _VOL_UP.search(t):
        return Intent("volume_up", raw=raw)
    if _VOL_DOWN.search(t):
        return Intent("volume_down", raw=raw)
    if _MUTE.search(t) and not _UNMUTE.search(t):
        return Intent("mute", raw=raw)
    if _UNMUTE.search(t):
        return Intent("unmute", raw=raw)

    if _NEXT.search(t):
        return Intent("media_next", raw=raw)
    if _PREV.search(t):
        return Intent("media_previous", raw=raw)
    if _PAUSE.search(t):
        return Intent("media_pause", raw=raw)
    if _PLAY.search(t):
        return Intent("media_play", raw=raw)

    if _LAUNCH.search(t):
        target = resolve_app(t)
        if target:
            return Intent("launch_app", {"app": target[0]}, raw=raw)

    if _HEALTH.search(t):
        return Intent("system_summary", raw=raw)
    if _BATTERY.search(t):
        return Intent("battery", raw=raw)
    if _DISK.search(t):
        return Intent("disk", raw=raw)
    if _MEMORY.search(t):
        return Intent("memory", raw=raw)
    if _CPU.search(t):
        return Intent("cpu", raw=raw)

    return Intent("unknown", raw=raw)
