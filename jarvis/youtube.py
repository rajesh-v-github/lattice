"""Minimal YouTube data access: Data API v3 plus an RSS fallback.

The Data API requires an API key (read-only quota). When no key is configured,
``channel_feed`` can still list a channel's recent uploads via its public RSS
feed — no key needed, but no search or statistics.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass

API_BASE = "https://www.googleapis.com/youtube/v3"
USER_AGENT = "JarvisLocal/0.1"


class YouTubeError(RuntimeError):
    """Raised for missing configuration or provider failures."""


@dataclass
class Video:
    video_id: str
    title: str
    channel_title: str
    published: str
    views: int | None = None


@dataclass
class Channel:
    channel_id: str
    name: str
    subscribers: int | None = None
    video_count: int | None = None
    url: str | None = None


@dataclass
class FeedItem:
    title: str
    url: str
    published: str


class YouTubeClient:
    """Thin wrapper over the read-only YouTube Data API v3 endpoints."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("JARVIS_YOUTUBE_API_KEY")
        if not self.api_key:
            raise YouTubeError(
                "YouTube Data API key not configured (set JARVIS_YOUTUBE_API_KEY)."
            )

    def _get_json(self, path: str, params: dict) -> dict:
        query = urllib.parse.urlencode({**params, "key": self.api_key})
        url = f"{API_BASE}{path}?{query}"
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise YouTubeError(f"YouTube API error {exc.code}: {exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise YouTubeError(f"Network error: {exc.reason}") from exc

    @staticmethod
    def _from_search_item(item: dict) -> Video:
        snippet = item.get("snippet", {})
        return Video(
            video_id=str(item.get("id", "")),
            title=str(snippet.get("title", "")),
            channel_title=str(snippet.get("channelTitle", "")),
            published=str(snippet.get("publishedAt", "")),
        )

    def search(self, query: str, max_results: int = 10) -> list[Video]:
        payload = self._get_json(
            "/search",
            {"part": "snippet", "type": "video", "q": query, "maxResults": max_results},
        )
        return [self._from_search_item(item) for item in payload.get("items", [])]

    def channel(self, channel_id: str) -> Channel:
        payload = self._get_json(
            "/channels",
            {"part": "snippet,statistics", "id": channel_id},
        )
        items = payload.get("items", [])
        if not items:
            raise YouTubeError("Channel not found.")
        item = items[0]
        statistics = item.get("statistics", {})
        return Channel(
            channel_id=channel_id,
            name=str(item.get("snippet", {}).get("title", channel_id)),
            subscribers=int(statistics.get("subscriberCount", 0)) or None,
            video_count=int(statistics.get("videoCount", 0)) or None,
            url=f"https://www.youtube.com/channel/{channel_id}",
        )

    def channel_videos(self, channel_id: str, max_results: int = 10) -> list[Video]:
        payload = self._get_json(
            "/search",
            {
                "part": "snippet",
                "type": "video",
                "channelId": channel_id,
                "maxResults": max_results,
            },
        )
        return [self._from_search_item(item) for item in payload.get("items", [])]

    def video(self, video_id: str) -> Video:
        payload = self._get_json(
            "/videos",
            {"part": "snippet,statistics", "id": video_id},
        )
        items = payload.get("items", [])
        if not items:
            raise YouTubeError("Video not found.")
        item = items[0]
        snippet = item.get("snippet", {})
        statistics = item.get("statistics", {})
        return Video(
            video_id=str(item.get("id", video_id)),
            title=str(snippet.get("title", "")),
            channel_title=str(snippet.get("channelTitle", "")),
            published=str(snippet.get("publishedAt", "")),
            views=int(statistics.get("viewCount", 0)) or None,
        )


def _child_text(element, tag: str, attr: str | None = None) -> str | None:
    for child in element:
        if child.tag.rsplit("}", 1)[-1] == tag:
            if attr:
                return child.attrib.get(attr)
            return child.text
    return None


def channel_feed(channel_id: str, max_items: int = 10) -> list[FeedItem]:
    """List recent uploads via the public RSS feed (no API key required)."""
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            root = ET.fromstring(response.read())
    except urllib.error.URLError as exc:
        raise YouTubeError(f"Could not read channel feed: {exc.reason}") from exc
    except ET.ParseError as exc:
        raise YouTubeError(f"Could not parse channel feed: {exc}") from exc
    entries = [
        element
        for element in root.iter()
        if element.tag.rsplit("}", 1)[-1] == "entry"
    ][:max_items]
    return [
        FeedItem(
            title=(_child_text(entry, "title") or "").strip(),
            url=(_child_text(entry, "link", attr="href") or "").strip(),
            published=(_child_text(entry, "published") or "").strip(),
        )
        for entry in entries
    ]
