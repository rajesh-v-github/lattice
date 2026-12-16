"""Unit tests for research helpers (no network required)."""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from jarvis import research


class UrlSafetyTests(unittest.TestCase):
    def test_blocks_local_and_private_targets(self) -> None:
        for url in [
            "http://127.0.0.1:8080/admin",
            "http://localhost:8080/",
            "file:///etc/passwd",
            "ftp://example.com/file",
        ]:
            with self.subTest(url=url):
                with self.assertRaises(research.ResearchError):
                    research.validate_public_url(url)

    def test_accepts_public_https(self) -> None:
        research.validate_public_url("https://example.com/article")

    def test_is_url(self) -> None:
        self.assertTrue(research.is_url("https://example.com"))
        self.assertTrue(research.is_url("http://example.com/x?y=1"))
        self.assertFalse(research.is_url("example.com"))
        self.assertFalse(research.is_url("ftp://example.com"))


class ParsingTests(unittest.TestCase):
    def test_html_to_text_strips_scripts_and_styles(self) -> None:
        html = """
        <html><head><title>Test Page</title><style>body{color:red}</style></head>
        <body><script>alert('x')</script><h1>Heading</h1><p>Hello <b>world</b>.</p></body></html>
        """
        title, text = research.html_to_text(html)
        self.assertEqual(title, "Test Page")
        self.assertIn("Heading", text)
        self.assertIn("Hello world.", text)
        self.assertNotIn("alert", text)
        self.assertNotIn("color:red", text)

    def test_backend_selection_precedence(self) -> None:
        clean = {
            "JARVIS_SEARXNG_URL": "",
            "JARVIS_BRAVE_API_KEY": "",
        }
        with mock.patch.dict(os.environ, clean, clear=False):
            self.assertEqual(research.select_backend(), "duckduckgo")
        with mock.patch.dict(os.environ, {"JARVIS_BRAVE_API_KEY": "key"}):
            self.assertEqual(research.select_backend(), "brave")
        with mock.patch.dict(os.environ, {"JARVIS_SEARXNG_URL": "http://searxng:8080"}):
            self.assertEqual(research.select_backend(), "searxng")
        with mock.patch.dict(os.environ, {"JARVIS_BRAVE_API_KEY": "key"}):
            self.assertEqual(research.select_backend("searxng"), "searxng")

    def test_empty_query_rejected(self) -> None:
        with self.assertRaises(research.ResearchError):
            research.web_search("   ")


class BackendParsingTests(unittest.TestCase):
    def test_searxng_parsing(self) -> None:
        payload = {"results": [{"title": "T", "url": "https://a.example", "content": "S"}]}
        with mock.patch.dict(os.environ, {"JARVIS_SEARXNG_URL": "http://searxng:8080"}):
            with mock.patch.object(research, "_http_get", return_value=json.dumps(payload)) as http:
                results = research._search_searxng("query", 3)
        self.assertEqual(results, [research.SearchResult("T", "https://a.example", "S")])
        self.assertIn("format=json", http.call_args.args[0])

    def test_brave_parsing(self) -> None:
        payload = {"web": {"results": [{"title": "T", "url": "https://a.example", "description": "S"}]}}
        with mock.patch.dict(os.environ, {"JARVIS_BRAVE_API_KEY": "key"}):
            with mock.patch.object(research, "_http_get", return_value=json.dumps(payload)) as http:
                results = research._search_brave("query", 3)
        self.assertEqual(results, [research.SearchResult("T", "https://a.example", "S")])
        self.assertIn("X-Subscription-Token", http.call_args.kwargs["headers"])

    def test_duckduckgo_parsing_and_redirect_decoding(self) -> None:
        page = """
        <div class="result">
          <a rel="nofollow" class="result__a"
             href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fpage&amp;rut=abc">
             Example &amp; Title</a>
          <a class="result__snippet" href="#">A short snippet.</a>
        </div>
        """
        with mock.patch.object(research, "_http_get", return_value=page):
            results = research._search_duckduckgo("query", 3)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, "Example & Title")
        self.assertEqual(results[0].url, "https://example.com/page")
        self.assertEqual(results[0].snippet, "A short snippet.")


if __name__ == "__main__":
    unittest.main()


class WeatherTests(unittest.TestCase):
    """Keyless Open-Meteo provider (no network: _http_get is patched)."""

    GEO = {
        "results": [
            {"name": "Hyderabad", "admin1": "Telangana", "country": "India", "latitude": 17.53, "longitude": 78.47}
        ]
    }
    FORECAST = {
        "current": {
            "time": "2026-12-15T15:00",
            "temperature_2m": 24.1,
            "apparent_temperature": 26.0,
            "weather_code": 61,
            "relative_humidity_2m": 68,
            "wind_speed_10m": 12.0,
            "precipitation": 1.2,
        },
        "daily": {
            "time": ["2026-12-15", "2026-12-16"],
            "temperature_2m_max": [27.0, 26.0],
            "temperature_2m_min": [17.0, 16.0],
            "precipitation_probability_max": [60, 20],
        },
    }

    def _patch(self, forecast=None):
        def fake(url, headers=None, timeout=20):
            payload = self.GEO if "geocoding" in url else (forecast or self.FORECAST)
            return json.dumps(payload)

        return mock.patch("jarvis.research._http_get", side_effect=fake)

    def test_detects_weather_questions(self) -> None:
        self.assertTrue(research.is_weather_query("what's the weather"))
        self.assertTrue(research.is_weather_query("will it rain in Hyderabad?"))
        self.assertFalse(research.is_weather_query("what is dharma"))

    def test_extracts_place(self) -> None:
        self.assertEqual(research._extract_place("weather in Hyderabad tomorrow"), "hyderabad")
        self.assertEqual(research._extract_place("will it rain in Hyderabad this weekend"), "hyderabad")
        self.assertEqual(research._extract_place("what's the weather"), "")

    def test_report_renders_conditions(self) -> None:
        with self._patch():
            text, url = research.weather_report("Hyderabad")
        self.assertIn("Hyderabad", text)
        self.assertIn("24.1", text)
        self.assertIn("slight rain", text)
        self.assertIn("27", text)
        self.assertIn("60", text)
        self.assertTrue(url.startswith("https://open-meteo.com"))

    def test_missing_place_returns_guidance(self) -> None:
        text, _ = research.direct_answer("what's the weather")
        self.assertIn("specific place", text)

    def test_unknown_place_reports_error(self) -> None:
        with mock.patch("jarvis.research._http_get", return_value=json.dumps({"results": []})):
            text, _ = research.direct_answer("weather in Xyzzy")
        self.assertIn("Could not find", text)

    def test_non_weather_falls_through(self) -> None:
        self.assertIsNone(research.direct_answer("what is dharma"))
