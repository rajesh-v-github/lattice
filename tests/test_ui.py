"""Local console tests: static assets, API, and safety guards."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from jarvis.assistant import Orchestrator
from jarvis.delegation import DelegatedResponse
from jarvis.ui import create_server


class StubOrchestrator:
    def __init__(self):
        self.calls = []

    def handle(self, text, speak_output=False, assume_yes=False):
        self.calls.append(text)
        return DelegatedResponse(
            text=f"echo: {text}",
            ok=True,
            executed=True,
            specialist="system",
            intent="echo",
            sources=["https://example.com"],
        )


def request(port, path, method="GET", payload=None, headers=None):
    url = f"http://127.0.0.1:{port}{path}"
    data = None
    request_headers = dict(headers or {})
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, method=method, headers=request_headers)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            body = response.read()
            return response.status, body, response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers.get("Content-Type", "")


class ServerTestCase(unittest.TestCase):
    def setUp(self):
        self.orchestrator = StubOrchestrator()
        self.server = create_server(port=0, orchestrator=self.orchestrator)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class StaticAndApiTests(ServerTestCase):
    def test_index_page(self) -> None:
        status, body, content_type = request(self.port, "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn(b"Jarvis", body)
        self.assertIn(b"agent-list", body)
        self.assertIn(b'id="boot"', body)
        self.assertIn(b'id="core"', body)

    def test_assets(self) -> None:
        for path, marker in (("/styles.css", b"--accent"), ("/app.js", b"/api/ask")):
            status, body, _ = request(self.port, path)
            self.assertEqual(status, 200)
            self.assertIn(marker, body)

    def test_agents_endpoint(self) -> None:
        status, body, _ = request(self.port, "/api/agents")
        self.assertEqual(status, 200)
        payload = json.loads(body)
        keys = [agent["key"] for agent in payload]
        self.assertIn("system", keys)
        self.assertIn("weather", keys)
        self.assertIn("accent", payload[0])

    def test_ask_endpoint(self) -> None:
        status, body, _ = request(self.port, "/api/ask", "POST", {"text": "hello there"})
        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertEqual(payload["text"], "echo: hello there")
        self.assertEqual(payload["specialist"], "system")
        self.assertEqual(self.orchestrator.calls, ["hello there"])

    def test_ask_rejects_empty_text(self) -> None:
        status, _, _ = request(self.port, "/api/ask", "POST", {"text": "  "})
        self.assertEqual(status, 400)

    def test_system_endpoint(self) -> None:
        status, body, _ = request(self.port, "/api/system")
        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertIn("cpu", payload)
        self.assertIn("memory", payload)

    def test_stats_counter(self) -> None:
        request(self.port, "/api/ask", "POST", {"text": "hello"})
        status, body, _ = request(self.port, "/api/stats")
        payload = json.loads(body)
        self.assertGreaterEqual(payload["requests"], 1)

    def test_transcribe_endpoint(self) -> None:
        from unittest import mock

        with mock.patch("jarvis.ui.stt_module.transcribe", return_value="spoken words"):
            request_ = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/transcribe",
                data=b"audio-bytes",
                method="POST",
                headers={"Content-Type": "audio/webm"},
            )
            with urllib.request.urlopen(request_, timeout=10) as response:
                payload = json.loads(response.read())
        self.assertEqual(payload["text"], "spoken words")

    def test_transcribe_reports_backend_errors(self) -> None:
        from unittest import mock

        with mock.patch("jarvis.ui.stt_module.transcribe", side_effect=ValueError("ffmpeg not found")):
            request_ = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/transcribe",
                data=b"audio-bytes",
                method="POST",
                headers={"Content-Type": "audio/webm"},
            )
            try:
                urllib.request.urlopen(request_, timeout=10)
                self.fail("expected an error status")
            except urllib.error.HTTPError as exc:
                payload = json.loads(exc.read())
                self.assertEqual(exc.code, 500)
                self.assertIn("ffmpeg", payload["error"])
                self.assertIn("install ffmpeg", payload["error"])

    def test_transcribe_rejects_silent_recording(self) -> None:
        from unittest import mock

        with mock.patch("jarvis.ui.stt_module.transcribe", return_value="   "):
            request_ = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/transcribe",
                data=b"silence",
                method="POST",
                headers={"Content-Type": "audio/webm"},
            )
            try:
                urllib.request.urlopen(request_, timeout=10)
                self.fail("expected an error status")
            except urllib.error.HTTPError as exc:
                payload = json.loads(exc.read())
                self.assertEqual(exc.code, 422)
                self.assertIn("no speech", payload["error"])

    def test_transcribe_rejects_empty_body(self) -> None:
        request_ = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/transcribe",
            data=b"",
            method="POST",
            headers={"Content-Type": "audio/webm"},
        )
        try:
            urllib.request.urlopen(request_, timeout=10)
            self.fail("expected a 400 response")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 400)

    def test_unknown_route(self) -> None:
        status, _, _ = request(self.port, "/nope")
        self.assertEqual(status, 404)


class SafetyTests(ServerTestCase):
    def test_rejects_foreign_host_header(self) -> None:
        status, _, _ = request(self.port, "/", headers={"Host": "evil.example"})
        self.assertEqual(status, 403)

    def test_accepts_preview_host(self) -> None:
        status, _, _ = request(self.port, "/api/agents", headers={"Host": "8765-abc123.e2b.app"})
        self.assertEqual(status, 200)

    def test_rejects_path_traversal(self) -> None:
        status, _, _ = request(self.port, "/../jarvis/config.py")
        self.assertEqual(status, 404)

    def test_rejects_oversized_body(self) -> None:
        status, _, _ = request(self.port, "/api/ask", "POST", {"text": "x" * 9000})
        self.assertEqual(status, 400)


class OrchestratorIntegrationTests(unittest.TestCase):
    def test_server_uses_real_orchestrator(self) -> None:
        server = create_server(port=0, orchestrator=Orchestrator())
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            status, body, _ = request(server.server_address[1], "/api/ask", "POST", {"text": "volume up"})
            self.assertEqual(status, 200)
            payload = json.loads(body)
            self.assertEqual(payload["specialist"], "system")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
