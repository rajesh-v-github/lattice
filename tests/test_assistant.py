"""Orchestrator routing tests with injected fakes (no network)."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from jarvis import research
from jarvis.assistant import Orchestrator


class FakeSearcher:
    def __init__(self, results):
        self.results = results

    def __call__(self, query, max_results=5):
        return self.results[:max_results]


def fake_fetch(url, max_chars=6000):
    return research.PageContent(url=url, title="Example Page", text="Example page content about things.")


RESULTS = [
    research.SearchResult("Example Title", "https://example.com", "An example snippet."),
]


class OrchestratorTests(unittest.TestCase):
    def test_system_command_routes_to_system(self) -> None:
        orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
        response = orchestrator.handle("volume up", speak_output=False)
        self.assertEqual(response.specialist, "system")
        self.assertEqual(response.intent, "volume_up")

    def test_research_query_routes_to_research(self) -> None:
        orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
        response = orchestrator.handle("search for example", speak_output=False)
        self.assertEqual(response.specialist, "research")
        self.assertTrue(response.executed)
        self.assertIn("example.com", response.text)
        self.assertEqual(response.sources, ["https://example.com"])

    def test_url_query_fetches_page(self) -> None:
        orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
        response = orchestrator.handle("https://example.com/page", speak_output=False)
        self.assertEqual(response.specialist, "research")
        self.assertIn("Example Page", response.text)

    def test_weather_query_uses_keyless_provider(self) -> None:
        class ExplodingSearcher:
            def __call__(self, query, max_results=5):
                raise AssertionError("weather questions must not reach the search engine")

        geo = json.dumps(
            {"results": [{"name": "Hyderabad", "latitude": 17.53, "longitude": 78.47}]}
        )
        forecast = json.dumps(
            {
                "current": {
                    "time": "2026-12-15T15:00",
                    "temperature_2m": 24.1,
                    "weather_code": 61,
                },
                "daily": {
                    "time": ["2026-12-15"],
                    "temperature_2m_max": [27.0],
                    "temperature_2m_min": [17.0],
                },
            }
        )

        def fake_http(url, headers=None, timeout=20):
            return geo if "geocoding" in url else forecast

        with mock.patch("jarvis.research._http_get", side_effect=fake_http):
            orchestrator = Orchestrator(searcher=ExplodingSearcher(), fetcher=fake_fetch)
            response = orchestrator.handle("what's the weather in Hyderabad", speak_output=False)

        self.assertEqual(response.specialist, "research")
        self.assertTrue(response.executed)
        self.assertIn("Hyderabad", response.text)
        self.assertIn("24.1", response.text)
        self.assertTrue(response.sources[0].startswith("https://open-meteo.com"))

    def test_greeting_is_answered(self) -> None:
        orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
        response = orchestrator.handle("hello", speak_output=False)
        self.assertTrue(response.ok)
        self.assertEqual(response.intent, "greeting")
        self.assertIn("Jarvis", response.text)

    def test_fallback_lists_capabilities(self) -> None:
        orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
        response = orchestrator.handle("make me a sandwich", speak_output=False)
        self.assertEqual(response.intent, "unknown")
        self.assertIn("weather", response.text)
        self.assertIn("GitHub", response.text)

    def test_gaming_query_routes_to_gaming(self) -> None:
        orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
        response = orchestrator.handle("what platforms is Tekken 8 on", speak_output=False)
        self.assertEqual(response.specialist, "gaming")
        self.assertIn("PlayStation 5", response.text)

    def test_email_routing(self) -> None:
        orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
        response = orchestrator.handle("show my unread email", speak_output=False)
        self.assertEqual(response.specialist, "email")

    def test_github_routing(self) -> None:
        orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
        response = orchestrator.handle("how are my repos doing", speak_output=False)
        self.assertEqual(response.specialist, "github")

    def test_health_routing(self) -> None:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.csv"
            path.write_text("date,metric,value\n2026-12-01,sleep,7\n", encoding="utf-8")
            orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
            response = orchestrator.handle(f"summarize my sleep metrics in {path}", speak_output=False)
        self.assertEqual(response.specialist, "health")

    def test_unknown_request_falls_back(self) -> None:
        orchestrator = Orchestrator(searcher=FakeSearcher(RESULTS), fetcher=fake_fetch)
        response = orchestrator.handle("tell me a joke", speak_output=False)
        self.assertEqual(response.specialist, "none")
        self.assertFalse(response.ok)
        self.assertIn("search the web", response.text)


if __name__ == "__main__":
    unittest.main()
