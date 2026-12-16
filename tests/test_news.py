"""News monitor tests (feed parsing and deduplication; no network)."""

from __future__ import annotations

import unittest

from jarvis import news


class FeedParsingTests(unittest.TestCase):
    SAMPLE = """<?xml version="1.0" encoding="utf-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Tekken 8 Update — Season Pass</title>
        <link href="https://example.com/tekken-update"/>
        <published>2026-12-01T10:00:00+05:30</published>
        <summary>New characters and balance changes.</summary>
      </entry>
    </feed>"""

    def test_feed_parsing(self) -> None:
        items = news._parse_feed(self.SAMPLE.encode())
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "Tekken 8 Update — Season Pass")
        self.assertEqual(items[0].url, "https://example.com/tekken-update")


class StoreTests(unittest.TestCase):
    def test_deduplication(self) -> None:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            store = news.NewsStore(Path(directory) / "state.json")
            item = news.NewsItem("source", "Title", "https://example.com/1", "2026-12-01")
            data = store.load()
            self.assertEqual(store.filter_new([item], data), [item])
            store.commit([item], data)
            self.assertEqual(store.filter_new([item], store.load()), [])


class MonitorTests(unittest.TestCase):
    def test_monitor_reports_only_new_items(self) -> None:
        import tempfile
        from pathlib import Path

        item = news.NewsItem("Rockstar", "New update", "https://example.com/x", "2026-12-01")

        def fetcher(source):
            return [item]

        with tempfile.TemporaryDirectory() as directory:
            monitor = news.NewsMonitor(
                [news.FeedSource("Rockstar", "https://example.com/feed")],
                news.NewsStore(Path(directory) / "state.json"),
                fetcher=fetcher,
            )
            first = monitor.fetch_new()
            second = monitor.fetch_new()
        self.assertEqual(len(first), 1)
        self.assertEqual(second, [])
        self.assertIn("New update", monitor.digest(first))


if __name__ == "__main__":
    unittest.main()
