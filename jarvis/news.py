"""Lightweight news monitoring for official publisher sites.

Design constraints:
- RSS/Atom feeds are preferred (stable, cheap, respectful of the site).
- HTML pages are a best-effort fallback: links are extracted, but dates and
  summaries may be missing.
- Everything is read-only. Nothing is posted, and the monitor keeps a local
  state file so the same item isn't reported twice.
- Source URLs are configurable; defaults may need adjustment as sites change.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

USER_AGENT = "JarvisLocal/0.1 (+local news monitor)"
TIMEOUT = 20
MAX_BYTES = 2_000_000


class NewsError(RuntimeError):
    """Raised for empty sources, blocked URLs, or unparseable feeds."""


@dataclass
class FeedSource:
    name: str
    url: str
    kind: str = "auto"  # "rss", "html", or "auto"


@dataclass
class NewsItem:
    source: str
    title: str
    url: str
    published: str = ""
    summary: str = ""


DEFAULT_SOURCES = [
    # Rockstar's RSS endpoint has changed before; if it 404s, the monitor
    # reports a warning and continues with the other sources. Override via
    # JARVIS_NEWS_SOURCES when a working URL is known.
    FeedSource(
        "Rockstar Newswire",
        "https://www.rockstargames.com/newswire/rss",
    ),
    FeedSource(
        "Bandai Namco Entertainment",
        "https://www.bandainamcoent.com/news/",
    ),
]


def sources_from_env() -> list[FeedSource] | None:
    raw = os.environ.get("JARVIS_NEWS_SOURCES", "").strip()
    if not raw:
        return None
    sources = []
    for index, url in enumerate(raw.split(",")):
        url = url.strip()
        if url:
            sources.append(FeedSource(f"source-{index + 1}", url))
    return sources or None


# --------------------------------------------------------------- fetching ---


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read(MAX_BYTES)
    except urllib.error.HTTPError as exc:
        raise NewsError(f"HTTP {exc.code} from {url}") from exc
    except urllib.error.URLError as exc:
        raise NewsError(f"Network error for {url}: {exc.reason}") from exc


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(element, tag: str, attr: str | None = None) -> str | None:
    for child in element:
        if _local_name(child.tag) == tag:
            if attr:
                return child.attrib.get(attr)
            return child.text
    return None


def _parse_feed(data: bytes) -> list[NewsItem]:
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise NewsError(f"Feed is not valid XML: {exc}") from exc
    entries = [element for element in root.iter() if _local_name(element.tag) == "entry"]
    items: list[NewsItem] = []
    for entry in entries:
        title = (_child(entry, "title") or "").strip()
        link = _child(entry, "link", attr="href") or _child(entry, "link") or ""
        published = _child(entry, "published") or _child(entry, "updated") or ""
        summary = _child(entry, "summary") or _child(entry, "description") or ""
        if not title:
            continue
        items.append(
            NewsItem(
                source="",
                title=title,
                url=link.strip(),
                published=published.strip(),
                summary=" ".join(summary.split())[:400],
            )
        )
    return items


def _parse_html_links(data: bytes, base_url: str) -> list[NewsItem]:
    """Best-effort fallback: extract anchors from a news listing page."""
    text = data.decode("utf-8", errors="replace")
    links = re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', text, re.S | re.I)
    items: list[NewsItem] = []
    seen: set[str] = set()
    for href, inner in links:
        title = re.sub(r"<[^>]+>", "", inner).strip()
        if not title or len(title) < 8:
            continue
        absolute = urllib.parse.urljoin(base_url, href)
        if absolute in seen:
            continue
        seen.add(absolute)
        items.append(NewsItem(source="", title=title, url=absolute))
        if len(items) >= 15:
            break
    return items


def fetch_items(source: FeedSource) -> list[NewsItem]:
    data = _fetch(source.url)
    items: list[NewsItem] = []
    if source.kind in {"auto", "rss"}:
        try:
            items = _parse_feed(data)
        except NewsError:
            items = []
    if not items and source.kind in {"auto", "html"}:
        items = _parse_html_links(data, source.url)
    for item in items:
        item.source = source.name
    if not items:
        raise NewsError(f"No readable items at {source.url}")
    return items


# ------------------------------------------------------------------ state ----


class NewsStore:
    """JSON-backed set of already-seen item keys."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def load(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _key(item: NewsItem) -> str:
        raw = f"{item.source}|{item.url}|{item.title}|{item.published}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()

    def filter_new(self, items: list[NewsItem], data: dict | None = None) -> list[NewsItem]:
        data = data if data is not None else self.load()
        return [item for item in items if self._key(item) not in data]

    def commit(self, items: list[NewsItem], data: dict | None = None) -> dict:
        data = data if data is not None else self.load()
        now = dt.datetime.utcnow().isoformat()
        for item in items:
            data[self._key(item)] = now
        self.save(data)
        return data


class NewsMonitor:
    """Fetches configured sources and returns items not seen before."""

    def __init__(self, sources: list[FeedSource], store: NewsStore | None = None, fetcher=None):
        self.sources = sources
        self.store = store or NewsStore(Path.home() / ".jarvis" / "news_state.json")
        self._fetcher = fetcher or fetch_items

    def fetch_new(self) -> list[NewsItem]:
        data = self.store.load()
        new_items: list[NewsItem] = []
        errors: list[str] = []
        for source in self.sources:
            try:
                items = self._fetcher(source)
            except NewsError as exc:
                errors.append(f"{source.name}: {exc}")
                continue
            new_items.extend(self.store.filter_new(items, data))
        if new_items:
            self.store.commit(new_items, data)
        self.last_errors = errors
        return new_items

    def digest(self, items: list[NewsItem]) -> str:
        if not items:
            return "No new items."
        lines = [f"{len(items)} new item(s):"]
        for item in items:
            published = f" [{item.published[:10]}]" if item.published else ""
            lines.append(f"• {item.source}{published} — {item.title}")
            if item.url:
                lines.append(f"  {item.url}")
        if self.last_errors:
            lines.append("")
            lines.append("Warnings: " + "; ".join(self.last_errors))
        return "\n".join(lines)
