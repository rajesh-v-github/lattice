"""YouTube adapter tests (RSS parsing only; no network)."""

from __future__ import annotations

import unittest
from unittest import mock

from jarvis import youtube


class ClientConfigurationTests(unittest.TestCase):
    def test_requires_api_key(self) -> None:
        with mock.patch.dict("os.environ", {"JARVIS_YOUTUBE_API_KEY": ""}):
            with self.assertRaises(youtube.YouTubeError):
                youtube.YouTubeClient()


class FeedParsingTests(unittest.TestCase):
    SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Episode 1 — Getting Started</title>
        <link href="https://www.youtube.com/watch?v=abc123"/>
        <published>2026-12-01T10:00:00+05:30</published>
      </entry>
      <entry>
        <title>Episode 2 — Advanced Moves</title>
        <link href="https://www.youtube.com/watch?v=def456"/>
        <published>2026-11-28T10:00:00+05:30</published>
      </entry>
    </feed>"""

    def test_channel_feed_parsing(self) -> None:
        from contextlib import contextmanager

        @contextmanager
        def fake_urlopen(*args, **kwargs):
            yield mock.Mock(read=lambda: self.SAMPLE.encode())

        with mock.patch("urllib.request.urlopen", fake_urlopen):
            items = youtube.channel_feed("UC123", max_items=5)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].title, "Episode 1 — Getting Started")
        self.assertIn("abc123", items[0].url)
        self.assertEqual(items[1].published[:10], "2026-11-28")


if __name__ == "__main__":
    unittest.main()
