"""Presentational metadata for each specialist.

The orchestrator owns routing; this module owns how each agent is *described*
in the local console. Keeping the two separate means an agent's UI identity
can change without touching dispatch logic.
"""

from __future__ import annotations

import importlib.util
import os

# Ordered exactly like the orchestrator's registry, so the console's roster
# matches dispatch order.
AGENTS = [
    {
        "key": "system",
        "name": "System",
        "glyph": "⚙",
        "accent": "#60a5fa",
        "role": "Deterministic controls",
        "blurb": "Volume, media keys, app launching, timers. Runs on the fast path and never needs a model.",
        "examples": ["volume up", "play / pause", "open notepad", "set a timer for 5 minutes"],
        "config": None,
    },
    {
        "key": "jyotisha",
        "name": "Jyotisha",
        "glyph": "☾",
        "accent": "#a78bfa",
        "role": "Astrology & timing",
        "blurb": "Rashis, nakshatras, navagrahas, numerology, vaastu — plus computed positions when ephem is installed.",
        "examples": ["where are the navagrahas", "what is my rashi", "is today a good time for a purchase"],
        "config": "ephem",
    },
    {
        "key": "mythology",
        "name": "Mythology",
        "glyph": "❁",
        "accent": "#fbbf24",
        "role": "Texts & ethics",
        "blurb": "Deities, epics, avatars and dharma themes, with ethical framing rather than moral verdicts.",
        "examples": ["what is dharma", "who is Karna", "tell me about Narasimha"],
        "config": None,
    },
    {
        "key": "gaming",
        "name": "Gaming",
        "glyph": "▣",
        "accent": "#fb7185",
        "role": "Consoles, titles, video plans",
        "blurb": "Platform facts, Tekken and GTA knowledge, channel data, guide outlines and footage inventory.",
        "examples": ["what platforms is Tekken 8 on", "build a guide series for Leo", "inventory my videos in /path"],
        "config": None,
    },
    {
        "key": "email",
        "name": "Email",
        "glyph": "✉",
        "accent": "#2dd4bf",
        "role": "Read-only inbox",
        "blurb": "Lists and filters messages, shows sender and snippet, drafts replies. Cannot send.",
        "examples": ["show my unread email", "draft a reply to the latest message"],
        "config": "email",
    },
    {
        "key": "github",
        "name": "GitHub",
        "glyph": "⑂",
        "accent": "#94a3b8",
        "role": "Repository health",
        "blurb": "Summarises repositories, open items, recent commits and workflow runs. Read-only; nothing is pushed.",
        "examples": ["how are my repos doing", "show owner/repo", "any failing workflows"],
        "config": "github",
    },
    {
        "key": "health",
        "name": "Health",
        "glyph": "◔",
        "accent": "#34d399",
        "role": "Local metrics",
        "blurb": "Summarises CSV/JSON metrics you supply — latest, average, range, trend — with general wellness context. Not medical advice.",
        "examples": ["summarize my sleep in metrics.csv", "how much sleep do I need", "summarise this file and make a PDF"],
        "config": None,
    },
    {
        "key": "jobs",
        "name": "Job Seeker",
        "glyph": "◈",
        "accent": "#f59e0b",
        "role": "Job search & matching",
        "blurb": "Searches public job boards, company career pages and ATS feeds for your role, location and experience; returns openings with links.",
        "examples": [
            "find senior python jobs in Hyderabad",
            "remote machine learning engineer openings",
            "entry level data analyst jobs in Bangalore",
        ],
        "config": None,
    },
    {
        "key": "research",
        "name": "Research",
        "glyph": "⌕",
        "accent": "#38bdf8",
        "role": "Web search & reading",
        "blurb": "Searches the configured backend, reads the top pages, returns numbered sources or a summary. Weather questions are answered separately below.",
        "examples": ["search for the latest news on …", "what changed in … this week"],
        "config": None,
    },
]

WEATHER = {
    "key": "weather",
    "name": "Weather",
    "glyph": "☁",
    "accent": "#7dd3fc",
    "role": "Keyless forecast",
    "blurb": "Open-Meteo geocoding plus forecast: current conditions and a three-day outlook, no key required.",
    "examples": ["weather in Hyderabad", "will it rain tomorrow"],
    "config": None,
}


def _has_ephem() -> bool:
    try:
        return importlib.util.find_spec("ephem") is not None
    except (ImportError, ValueError):
        return False


def status_for(agent: dict) -> str:
    """Return 'ready' or 'needs config' for the console's status dot."""
    key = agent.get("config")
    if key == "email":
        return "ready" if os.environ.get("JARVIS_EMAIL_HOST") else "needs config"
    if key == "github":
        return "ready" if os.environ.get("JARVIS_GITHUB_TOKEN") else "needs config"
    if key == "ephem":
        return "ready" if _has_ephem() else "needs config"
    return "ready"


def public_agents() -> list[dict]:
    """Serialisable roster for the console (never exposes credentials)."""
    agents = []
    for agent in AGENTS:
        entry = dict(agent)
        entry["status"] = status_for(agent)
        agents.append(entry)
    weather = dict(WEATHER)
    weather["status"] = "ready"
    weather["subtitle"] = "powered by Open-Meteo"
    agents.append(weather)
    return agents
