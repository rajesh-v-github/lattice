"""Local desktop console: a tiny HTTP server with a self-contained web UI.

Bound to loopback by default. The page is static (no CDN, no build step), and
all requests are handled by the same Orchestrator the CLI uses, so the console
is a view over identical behaviour rather than a second implementation.
"""

from __future__ import annotations

import json
import os
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import tempfile

from . import stt as stt_module
from .agents import public_agents
from .assistant import Orchestrator
from .config import Config
from .system import read_state

WEB_DIR = Path(__file__).parent / "web"
MAX_BODY_BYTES = 4096
ALLOWED_HOSTS = {"localhost", "127.0.0.1", "::1", "[::1]"}
# The Arena preview proxy forwards requests under a per-sandbox hostname; the
# console must accept that Host header when explicitly exposed in the sandbox.
ALLOWED_HOST_SUFFIX = ".e2b.app"
DEFAULT_PORT = 8765


def _json_bytes(payload: Any) -> bytes:
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _read_audit(limit: int, path: Path | None = None) -> list[dict]:
    audit_path = path or (Config().home / "audit.jsonl")
    if not audit_path.exists():
        return []
    try:
        lines = audit_path.read_text(encoding="utf-8").splitlines()[-limit:]
    except OSError:
        return []
    entries = []
    for line in lines:
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue
    return entries


class UIRequestHandler(BaseHTTPRequestHandler):
    server_version = "JarvisUI/0.1"

    # ------------------------------------------------------------- helpers --
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_json(self, status: int, payload: Any) -> None:
        self._send(status, _json_bytes(payload), "application/json; charset=utf-8")

    def _host_allowed(self) -> bool:
        host = self.headers.get("Host", "")
        base = host.split(":")[0].lower()
        return base in ALLOWED_HOSTS or base.endswith(ALLOWED_HOST_SUFFIX)

    def _route(self) -> None:
        if not self._host_allowed():
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "unexpected Host header"})
            return
        parsed = urlparse(self.path)
        path = parsed.path
        if path in {"/", "/index.html"}:
            return self._serve_static("index.html", "text/html; charset=utf-8")
        if path == "/styles.css":
            return self._serve_static("styles.css", "text/css; charset=utf-8")
        if path == "/app.js":
            return self._serve_static("app.js", "text/javascript; charset=utf-8")
        if path == "/api/agents":
            return self._send_json(200, public_agents())
        if path == "/api/system":
            try:
                state = read_state()
            except Exception as exc:  # pragma: no cover - defensive
                return self._send_json(500, {"error": str(exc)})
            return self._send_json(
                200,
                {
                    "cpu": state.cpu_percent,
                    "memory": state.memory_percent,
                    "disk_free": state.disk_free_percent,
                    "battery": state.battery_percent,
                    "charging": state.battery_charging,
                    "disk_path": state.disk_path,
                    "error": state.error,
                    "ts": time.time(),
                },
            )
        if path == "/api/stats":
            return self._send_json(200, self.server.stats)
        if path == "/api/audit":
            limit = min(int(parse_qs(parsed.query).get("limit", ["50"])[0]), 500)
            return self._send_json(200, _read_audit(limit))
        if path == "/api/ask":
            return self._handle_ask()
        if path == "/api/transcribe":
            return self._handle_transcribe()
        self._send_json(404, {"error": "not found"})

    def _serve_static(self, filename: str, content_type: str) -> None:
        path = (WEB_DIR / filename).resolve()
        if not path.is_relative_to(WEB_DIR.resolve()) or not path.exists():
            return self._send_json(404, {"error": "not found"})
        self._send(200, path.read_bytes(), content_type)

    def _handle_ask(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY_BYTES:
            return self._send_json(400, {"error": "invalid request body"})
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            text = payload.get("text", "")
        except (ValueError, UnicodeDecodeError):
            return self._send_json(400, {"error": "invalid JSON"})
        if not isinstance(text, str) or not text.strip():
            return self._send_json(400, {"error": "text is required"})
        started = time.perf_counter()
        try:
            response = self.server.app.handle(text, speak_output=False)
        except Exception as exc:  # pragma: no cover - defensive boundary
            return self._send_json(500, {"error": f"request failed: {exc}"})
        elapsed = round((time.perf_counter() - started) * 1000)
        self.server.stats["requests"] = self.server.stats.get("requests", 0) + 1
        self.server.stats["total_ms"] = self.server.stats.get("total_ms", 0) + elapsed
        return self._send_json(
            200,
            {
                "text": response.text,
                "specialist": response.specialist,
                "intent": response.intent,
                "ok": response.ok,
                "executed": response.executed,
                "sources": response.sources,
                "files": response.files,
                "elapsed_ms": elapsed,
            },
        )

    # -------------------------------------------------------------- verbs --
    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        self._route()

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/ask":
            self._handle_ask()
        elif path == "/api/transcribe":
            self._handle_transcribe()
        else:
            self._send_json(404, {"error": "not found"})

    def _handle_transcribe(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > 25 * 1024 * 1024:
            return self._send_json(400, {"error": "invalid audio payload"})
        content_type = self.headers.get("Content-Type", "")
        suffix = ".webm" if "webm" in content_type else ".wav"
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
                handle.write(self.rfile.read(length))
                path = handle.name
        except OSError as exc:
            return self._send_json(500, {"error": f"could not stage audio: {exc}"})
        started = time.perf_counter()
        try:
            text = stt_module.transcribe(path)
        except RuntimeError as exc:
            return self._send_json(503, {"error": str(exc)})
        except Exception as exc:  # pragma: no cover - defensive
            detail = f"transcription failed: {exc}"
            if "ffmpeg" in detail.lower():
                detail += (
                    " (the recorder produces WebM; install ffmpeg so faster-whisper can decode it, "
                    "or record to WAV)"
                )
            return self._send_json(500, {"error": detail})
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        cleaned = (text or "").strip()
        if not cleaned:
            return self._send_json(422, {"error": "no speech detected in the recording"})
        return self._send_json(
            200,
            {"text": cleaned, "elapsed_ms": round((time.perf_counter() - started) * 1000)},
        )

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Keep the console quiet; the audit log is the durable record.
        return


def create_server(
    port: int = DEFAULT_PORT,
    host: str = "127.0.0.1",
    orchestrator: Orchestrator | None = None,
) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), UIRequestHandler)
    server.app = orchestrator or Orchestrator(Config())
    server.stats = {"requests": 0, "total_ms": 0}
    server.daemon_threads = True
    return server


def serve(port: int = DEFAULT_PORT, host: str = "127.0.0.1", open_browser: bool = True) -> int:
    """Run the console until interrupted."""
    import webbrowser

    server = create_server(port=port, host=host)
    url = f"http://{host}:{port}/"
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    print(f"Jarvis console: {url}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0
