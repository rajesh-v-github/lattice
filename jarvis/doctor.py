"""Environment check: python -m jarvis doctor."""

from __future__ import annotations

import importlib.util
import os
import platform
import sys
from pathlib import Path

CHECKS = [
    ("psutil (system readings)", "psutil", True),
    ("pycaw (volume control)", "pycaw", False),
    ("comtypes (pycaw dependency)", "comtypes", False),
    ("pyttsx3 (spoken feedback)", "pyttsx3", False),
    ("faster-whisper (local speech-to-text)", "faster_whisper", False),
    ("openWakeWord (wake word)", "openwakeword", False),
    ("sounddevice (microphone)", "sounddevice", False),
    ("ephem (planetary positions)", "ephem", False),
    ("ffprobe (clip durations)", "ffprobe", False),
]


def _check(label: str, import_name: str, required: bool) -> bool:
    try:
        found = importlib.util.find_spec(import_name) is not None
    except (ImportError, ValueError):
        found = False
    status = "OK" if found else "missing"
    if required:
        suffix = ""
    elif "ephem" in label:
        suffix = "  (optional — astrology)"
    elif "ffprobe" in label:
        suffix = "  (optional — footage)"
    else:
        suffix = "  (optional — voice pipeline)"
    print(f"[{status}] {label}{suffix}")
    return found


def _check_web_stack() -> None:
    searxng = os.environ.get("JARVIS_SEARXNG_URL")
    brave = os.environ.get("JARVIS_BRAVE_API_KEY")
    if searxng:
        print(f"[OK] Web search: SearXNG ({searxng})")
    elif brave:
        print("[OK] Web search: Brave Search API")
    else:
        print("[--] Web search: DuckDuckGo HTML (best-effort; configure SearXNG or Brave for reliability)")

    llm_base = os.environ.get("JARVIS_LLM_BASE_URL")
    if llm_base:
        print(f"[OK] LLM endpoint: {llm_base}")
    else:
        print("[--] LLM endpoint: not configured (research returns numbered sources)")

    youtube_key = os.environ.get("JARVIS_YOUTUBE_API_KEY")
    if youtube_key:
        print("[OK] YouTube Data API key configured")
    elif os.environ.get("JARVIS_YOUTUBE_CHANNEL_ID"):
        print("[--] YouTube channel configured; API key missing (RSS fallback available)")
    else:
        print("[--] YouTube: no API key or channel configured (RSS fallback needs a channel ID)")

    print("[OK] Weather: Open-Meteo (keyless, built-in)")
    print("[--] News monitor: Rockstar Newswire + Bandai Namco; override with JARVIS_NEWS_SOURCES")

    if os.environ.get("JARVIS_EMAIL_HOST"):
        print("[OK] Email configured (IMAP; read-only, no sending)")
    else:
        print("[--] Email: not configured (JARVIS_EMAIL_HOST/USER/PASSWORD)")
    if os.environ.get("JARVIS_GITHUB_TOKEN"):
        print("[OK] GitHub token configured (read-only API)")
    else:
        print("[--] GitHub: no token (JARVIS_GITHUB_TOKEN)")
    print("[--] Health: local files only; no cloud sync configured")
    print("[OK] PDF reports: built-in writer (no external dependency)")


def run() -> int:
    print("Jarvis environment check\n")
    print(f"Python: {sys.version.split()[0]}   Platform: {platform.platform()}")

    required_ok = True
    missing_optional = []
    for label, name, required in CHECKS:
        ok = _check(label, name, required)
        if required and not ok:
            required_ok = False
        elif not ok:
            missing_optional.append(label.split(" (")[0])

    _check_web_stack()

    try:
        probe = Path.home() / ".jarvis" / "_write_test"
        probe.parent.mkdir(parents=True, exist_ok=True)
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        print("[OK] Audit directory writable (~/.jarvis)")
    except OSError as exc:
        print(f"[--] Audit directory not writable: {exc}")
        required_ok = False

    print()
    if required_ok:
        if missing_optional:
            print(f"Core is ready. Optional pieces not yet installed: {', '.join(missing_optional)}.")
            if any(k in missing_optional for k in ("pycaw", "pyttsx3", "faster-whisper", "openWakeWord", "sounddevice")):
                print("  voice pipeline: pip install -r requirements-voice.txt")
            if "ephem" in missing_optional:
                print("  planetary positions: pip install -r requirements-astrology.txt")
            if "ffprobe" in missing_optional:
                print("  clip durations: install FFmpeg so ffprobe is on PATH (footage inventory still works without it)")
        else:
            print("Core is ready. Every optional piece is installed.")
    return 0 if required_ok else 1
