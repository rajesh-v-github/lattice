"""Gaming knowledge module and video-planning helpers.

The knowledge base is intentionally conservative: platform generations and
release years are factual and stable; release timing for unlaunched titles is
marked as unconfirmed rather than guessed. Users are pointed to current news
for anything that changes.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import content, footage
from .config import Config
from .delegation import DelegatedResponse
from .news import DEFAULT_SOURCES, NewsError, NewsMonitor, NewsStore, sources_from_env
from .youtube import YouTubeClient, YouTubeError, channel_feed

PLATFORMS = [
    {
        "name": "Xbox 360",
        "year": 2005,
        "notes": "Seventh-generation console; library of arcade, survival and licensed titles.",
    },
    {
        "name": "Xbox One",
        "year": 2013,
        "notes": "Eighth-generation console; digital and disc releases.",
    },
    {
        "name": "Xbox One S",
        "year": 2016,
        "notes": "Slim revision of Xbox One; smaller form factor, 4K video support.",
    },
    {
        "name": "Xbox Series S",
        "year": 2020,
        "notes": "Current-generation digital-first console; compact, lower-cost hardware.",
    },
    {
        "name": "Xbox Series X",
        "year": 2020,
        "notes": "Current-generation flagship console; disc drive, highest Xbox hardware tier.",
    },
    {
        "name": "PlayStation 4",
        "year": 2013,
        "notes": "Eighth-generation console; large legacy library.",
    },
    {
        "name": "PlayStation 5",
        "year": 2020,
        "notes": "Current-generation console; disc and digital editions.",
    },
    {
        "name": "PlayStation 6",
        "year": None,
        "notes": "No confirmed launch information in this knowledge base; treat any "
                "speculation as unconfirmed and check current news.",
    },
]

GAMES = {
    "tekken trilogy": {
        "title": "Tekken Trilogy",
        "years": "2005 (arcade and PlayStation 2)",
        "platforms": ["PlayStation 2"],
        "genre": "fighting / arcade",
        "notes": (
            "A compilation of Tekken 1–3 with an expanded roster; a classic "
            "arcade-style fighter. It predates the Xbox era and is not officially "
            "available on Xbox or PlayStation 4/5."
        ),
    },
    "tekken 8": {
        "title": "Tekken 8",
        "years": "2024",
        "platforms": ["PlayStation 5", "Xbox Series X|S", "PC"],
        "genre": "fighting",
        "notes": (
            "The current mainline entry in the Tekken series, continuing the Mishima "
            "family storyline with new mechanics and a seasonal-style content model."
        ),
    },
    "gta v": {
        "title": "Grand Theft Auto V",
        "years": "2013 (PlayStation 3, Xbox 360); 2014 remaster (PlayStation 4, Xbox One); 2015 (PC)",
        "platforms": ["PlayStation 3", "Xbox 360", "PlayStation 4", "Xbox One", "PC"],
        "genre": "open world / action",
        "notes": (
            "A long-running open-world title with three protagonists; still widely "
            "played and discussed years after release."
        ),
    },
    "gta vi": {
        "title": "Grand Theft Auto VI",
        "years": "Announced; release timing not confirmed in this knowledge base",
        "platforms": ["PlayStation 5", "Xbox Series X|S"],
        "genre": "open world / action",
        "notes": (
            "Rockstar's next mainline entry. Treat any specific date or feature "
            "claim as provisional and check current official announcements."
        ),
    },
}

GENRES = [
    {
        "name": "arcade",
        "telugu": "ఆర్కేడ్",
        "examples": "Pac-Man, Street Fighter, Tekken, Mortal Kombat, pinball collections",
    },
    {
        "name": "survival",
        "telugu": "సాగడి",
        "examples": "Minecraft, The Forest, Subnautica, Grounded, Ark: Survival Evolved",
    },
    {
        "name": "mythological",
        "telugu": "పురాణ",
        "examples": "Raji: An Ancient Epic (Indian mythology, PlayStation); niche genre with limited console releases",
    },
]


def find_game(title: str) -> dict | None:
    lowered = (title or "").lower()
    for key, entry in GAMES.items():
        if key in lowered or entry["title"].lower() in lowered:
            return entry
    return None


def find_platform(name: str) -> dict | None:
    lowered = (name or "").lower()
    for platform in PLATFORMS:
        if platform["name"].lower() in lowered:
            return platform
    return None


def build_video_outline(game_title: str, platform: str | None = None, length: str = "8–10 minutes") -> str:
    """Draft a structured video outline; returns plain text."""
    entry = find_game(game_title)
    title = entry["title"] if entry else game_title
    platform_line = f" — {platform}" if platform else ""
    lines = [
        f"Working title: {title}{platform_line}",
        "",
        "Hook (0:00–0:30): one striking moment or question that frames the video.",
        "Context (0:30–1:30): what the game is, its history, and why it matters now.",
        "Core section (1:30–7:00): gameplay beats, mechanics, or story moments; "
        "keep clips short and captions clear.",
        "Insight or tips (7:00–9:00): one genuinely useful observation viewers "
        "can't get from a trailer.",
        "Outro (9:00–10:00): recap, next-video tease, and a single call to action.",
        "",
        "Suggested tags: " + ", ".join(suggest_tags(title, platform)),
    ]
    return "\n".join(lines)


def suggest_tags(title: str, platform: str | None = None) -> list[str]:
    tags = [title]
    if platform:
        tags.append(platform)
    entry = find_game(title)
    if entry:
        tags.append(entry["genre"])
    tags.extend(["gameplay", "tips"])
    return tags


class GamingSpecialist:
    """Platform/game knowledge, channel data and video planning."""

    name = "gaming"

    def __init__(
        self,
        config: Config | None = None,
        youtube_client=None,
        channel_id: str | None = None,
    ):
        self.config = config or Config()
        self._youtube = youtube_client
        self._channel_id = channel_id or os.environ.get("JARVIS_YOUTUBE_CHANNEL_ID")

    # ------------------------------------------------------------ routing ----

    def handles(self, text: str) -> bool:
        lowered = (text or "").lower()
        if self._asks_official_updates(lowered):
            return True
        if re.search(r"\b(search|news|latest|review|price|where to buy|release date)\b", lowered):
            return False
        return any(re.search(pattern, lowered) for pattern in _PATTERNS)

    # -------------------------------------------------------------- branches ---

    def execute(self, text: str, speak_output: bool = False, assume_yes: bool = False) -> DelegatedResponse:
        lowered = (text or "").lower()
        try:
            if self._asks_official_updates(lowered):
                return self._updates_response()
            if self._asks_footage(lowered):
                return self._footage_response(text)
            platform = self._platform_query(lowered)
            if platform:
                return self._platform_response(platform)
            if self._asks_guide(lowered):
                return self._guide_response(text)
            if self._asks_video_creation(lowered):
                return self._video_response(text)
            if self._asks_channel(lowered):
                return self._channel_response()
            game = find_game(text)
            if game:
                return self._game_response(game)
            return self._knowledge_response(lowered)
        except YouTubeError as exc:
            return DelegatedResponse(
                f"YouTube data unavailable: {exc}",
                False,
                False,
                self.name,
                "gaming",
            )
        except Exception as exc:
            return DelegatedResponse(
                f"Could not answer that: {exc}",
                False,
                False,
                self.name,
                "gaming",
            )

    # -------------------------------------------------------------- helpers ----

    def _asks_official_updates(self, lowered: str) -> bool:
        if "search" in lowered:
            return False  # explicit web search belongs to the research specialist
        publisher = any(token in lowered for token in ("bandai namco", "rockstar"))
        updates = any(token in lowered for token in ("update", "updates", "announce", "news"))
        return updates and (publisher or "tekken" in lowered)

    def _asks_footage(self, lowered: str) -> bool:
        return any(
            token in lowered
            for token in ("my videos", "recorded", "clips", "footage folder", "my footage")
        )

    def _asks_guide(self, lowered: str) -> bool:
        return any(
            token in lowered
            for token in ("guide", "series", "matchup", "match-up", "build a series")
        )

    @staticmethod
    def _extract_directory(text: str) -> str | None:
        for token in text.replace("\\", " ").split():
            cleaned = token.strip("\"'()[],")
            if "/" in cleaned and Path(cleaned).is_dir():
                return cleaned
        return None

    def _asks_video_creation(self, lowered: str) -> bool:
        return any(
            token in lowered
            for token in ("script", "thumbnail", "footage", "make a video", "youtube video", "video idea")
        )

    def _asks_channel(self, lowered: str) -> bool:
        return "youtube" in lowered or "channel" in lowered or "subscriber" in lowered

    def _platform_query(self, lowered: str) -> dict | None:
        for platform in PLATFORMS:
            if platform["name"].lower() in lowered:
                return platform
        return None

    # ------------------------------------------------------------- responses --

    def _updates_response(self) -> DelegatedResponse:
        config = Config()
        monitor = NewsMonitor(
            sources_from_env() or DEFAULT_SOURCES,
            NewsStore(config.home / "news_state.json"),
        )
        try:
            items = monitor.fetch_new()
        except NewsError as exc:
            return DelegatedResponse(
                f"Could not check publisher updates: {exc}",
                False,
                False,
                self.name,
                "news",
            )
        return DelegatedResponse(
            monitor.digest(items),
            True,
            False,
            self.name,
            "news",
        )

    def _footage_response(self, text: str) -> DelegatedResponse:
        directory = self._extract_directory(text)
        if not directory:
            return DelegatedResponse(
                "Point me at your recordings folder — for example: "
                "'inventory my videos in /path/to/recordings'.",
                False,
                False,
                self.name,
                "footage",
            )
        try:
            clips = footage.inventory(directory)
        except ValueError as exc:
            return DelegatedResponse(str(exc), False, False, self.name, "footage")
        if not clips:
            return DelegatedResponse(
                f"No video files found in {directory}.",
                False,
                False,
                self.name,
                "footage",
            )
        lines = [f"{len(clips)} clip(s) in {directory}:"]
        for clip in clips:
            duration = f"{clip.duration_seconds:.0f}s" if clip.duration_seconds else "duration unknown"
            lines.append(f"• {Path(clip.path).name} — {clip.size_bytes / 1_000_000:.1f} MB, {duration}")
        lines.append("")
        lines.append(
            "Tip: name clips by situation (e.g. 'round3-punish.mp4') so guide "
            "segments can be matched to them quickly."
        )
        return DelegatedResponse("\n".join(lines), True, False, self.name, "footage")

    def _guide_response(self, text: str) -> DelegatedResponse:
        found = content.find_character(text)
        mode = "Ranked" if any(token in text.lower() for token in ("rank", "ranked", "rank mode")) else "Ranked"
        if not found:
            if "tekken" in text.lower():
                found = content.find_character("Leo")
            else:
                return DelegatedResponse(
                    "Which character should the guide cover? For example: "
                    "'build a guide series for Leo'.",
                    False,
                    False,
                    self.name,
                    "guide",
                )
        _, entry = found
        plans = content.build_character_series(entry["name"], mode)
        lines = [f"Guide series plan for {entry['name']} ({entry['series']}):"]
        for plan in plans:
            lines.append(f"{plan.position}. {plan.title} — {plan.goal}")
        lines.append("")
        lines.append(content.build_matchup_matrix())
        lines.append("")
        meta = content.suggest_series_metadata(entry["name"], mode)
        lines.append("Suggested titles: " + " | ".join(meta["titles"]))
        lines.append("Suggested tags: " + ", ".join(meta["tags"]))
        return DelegatedResponse("\n".join(lines), True, False, self.name, "guide")

    def _video_response(self, text: str) -> DelegatedResponse:
        game = find_game(text)
        platform_match = self._platform_query(text.lower())
        platform = platform_match["name"] if platform_match else None
        outline = build_video_outline(game["title"] if game else text, platform)
        meta = content.suggest_series_metadata(game["title"] if game else text, "Ranked")
        outline = outline + "\n\nSuggested tags: " + ", ".join(meta["tags"])
        return DelegatedResponse(
            outline,
            True,
            False,
            self.name,
            "video-planning",
        )

    def _channel_response(self) -> DelegatedResponse:
        if not self._channel_id:
            return DelegatedResponse(
                "No channel configured. Set JARVIS_YOUTUBE_CHANNEL_ID (and "
                "JARVIS_YOUTUBE_API_KEY for statistics) to query channel data.",
                False,
                False,
                self.name,
                "youtube",
            )
        try:
            client = self._youtube or YouTubeClient()
            channel = client.channel(self._channel_id)
            videos = client.channel_videos(self._channel_id, max_results=5)
        except YouTubeError as exc:
            try:
                feed = channel_feed(self._channel_id, max_items=5)
                items = "\n".join(f"• {item.title}" for item in feed)
                return DelegatedResponse(
                    f"Recent uploads for channel {self._channel_id} (via RSS):\n{items}",
                    True,
                    False,
                    self.name,
                    "youtube",
                )
            except YouTubeError:
                return DelegatedResponse(
                    f"Channel data unavailable: {exc}",
                    False,
                    False,
                    self.name,
                    "youtube",
                )
        lines = [
            f"Channel: {channel.name}",
            f"Subscribers: {channel.subscribers or 'unknown'}",
            f"Videos: {channel.video_count or 'unknown'}",
            "Recent uploads:",
        ]
        lines.extend(f"• {video.title} ({video.published[:10]})" for video in videos)
        return DelegatedResponse("\n".join(lines), True, False, self.name, "youtube")

    def _platform_response(self, platform: dict) -> DelegatedResponse:
        year = platform["year"] if platform["year"] else "not announced"
        return DelegatedResponse(
            f"{platform['name']} ({year}): {platform['notes']}",
            True,
            False,
            self.name,
            "platform",
        )

    def _game_response(self, game: dict) -> DelegatedResponse:
        lines = [
            f"{game['title']} — {game['years']}",
            f"Platforms: {', '.join(game['platforms'])}",
            f"Genre: {game['genre']}",
            game["notes"],
        ]
        return DelegatedResponse("\n".join(lines), True, False, self.name, "game")

    def _knowledge_response(self, lowered: str) -> DelegatedResponse:
        if any(token in lowered for token in ("arcade", "ఆర్కేడ్")):
            lines = ["Arcade-style games emphasize score, short sessions, and mastery:"]
            for genre in GENRES:
                if genre["name"] == "arcade":
                    lines.append(f"• {genre['examples']}")
            return DelegatedResponse("\n".join(lines), True, False, self.name, "genre")
        if any(token in lowered for token in ("survival", "సాగడి")):
            return DelegatedResponse(
                "Survival games focus on resource management, crafting, and "
                "environmental pressure. Console examples include Minecraft, "
                "Grounded and Ark: Survival Evolved.",
                True,
                False,
                self.name,
                "genre",
            )
        if any(token in lowered for token in ("mytholog", "పురాణ")):
            return DelegatedResponse(
                "Mythology-themed console games are a niche; Raji: An Ancient Epic "
                "is a notable Indian-mythology example on PlayStation. For Hindu "
                "mythology and ethics, ask the mythology specialist instead.",
                True,
                False,
                self.name,
                "genre",
            )
        return DelegatedResponse(
            "I know platform generations, the games you've mentioned, and genre "
            "landscapes. Ask about a console, a specific title, channel data, or "
            "a video outline.",
            True,
            False,
            self.name,
            "knowledge",
        )


_PATTERNS = (
    r"\bxbox\b",
    r"\bplaystation\b",
    r"\bconsole\b",
    r"\bgameplay\b",
    r"\btekken\b",
    r"\bgta\b",
    r"\bgrand theft\b",
    r"\barcade\b",
    r"\bsurvival\b",
    r"\byoutube\b",
    r"\bchannel\b",
    r"\bsubscriber",
    r"\bscript\b",
    r"\bthumbnail\b",
    r"\bfootage\b",
    r"\bmake a video\b",
    r"\bstream\b",
    r"\bguide\b",
    r"\bseries\b",
    r"\bmatch-?up\b",
    r"\bmy videos?\b",
    r"\brecorded\b",
    r"\bclips?\b",
    r"\brank mode\b",
)
