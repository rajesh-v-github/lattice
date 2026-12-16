"""Command-line entry point.

Usage:
    python -m jarvis "volume down"
    python -m jarvis --no-speak --yes "lock the screen"
    python -m jarvis                 # interactive REPL
    python -m jarvis doctor
    python -m jarvis listen          # wake-word loop (optional deps)
    python -m jarvis ask "latest news on ..."   # explicit research query
    python -m jarvis news            # publisher update digest (--watch to poll)
    python -m jarvis health --file metrics.csv --out report.pdf
    python -m jarvis ui --port 8765
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import wave
from pathlib import Path

from .assistant import Orchestrator
from .config import Config
from . import doctor


def _run_once(orchestrator: Orchestrator, text: str, args: argparse.Namespace) -> int:
    response = orchestrator.handle(
        text,
        speak_output=not args.no_speak,
        assume_yes=args.yes,
    )
    if args.json:
        payload = {
            "input": text,
            "specialist": response.specialist,
            "intent": response.intent,
            "sources": response.sources,
            "ok": response.ok,
            "executed": response.executed,
            "files": response.files,
            "response": response.text,
        }
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(response.text)
    return 0


def _find_wake_model() -> Path | None:
    candidates = [
        Path("models") / "hey_jarvis.onnx",
        Path(__file__).resolve().parent / "models" / "hey_jarvis.onnx",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _listen(args: argparse.Namespace) -> int:
    config = Config()
    try:
        import numpy as np
        import sounddevice as sd

        from .stt import transcribe
        from .wakeword import WakeWordListener
    except ImportError as exc:
        print(f"Voice pipeline unavailable: {exc}")
        print("Install it with: pip install -r requirements-voice.txt")
        return 1

    model_path = _find_wake_model()
    if model_path is None:
        print("Wake-word model not found. Place hey_jarvis.onnx in ./models/ (see openWakeWord docs).")
        return 1

    listener = WakeWordListener(str(model_path), config.wake_word)
    agent = Orchestrator(config)
    threshold = 0.5
    print(f"Listening for '{config.wake_word}' — press Ctrl+C to stop.")

    with sd.InputStream(samplerate=16000, channels=1, dtype="float32") as stream:
        while True:
            try:
                chunk = stream.read(1280)[:, 0]
            except KeyboardInterrupt:
                break

            pcm = (chunk * 32767).astype(np.int16)
            score = listener.predict(pcm)
            if score < threshold:
                continue

            print(f"\n[score {score:.2f}] Wake word detected — recording...")
            frames = []
            for _ in range(int(1.5 * 16000 / 1280)):
                frames.append(stream.read(1280)[:, 0])
            audio = np.concatenate(frames)

            fd, path = tempfile.mkstemp(suffix=".wav")
            os.close(fd)
            try:
                with wave.open(path, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(16000)
                    wf.writeframes(audio.astype(np.int16).tobytes())
                text = transcribe(path, config.stt_model)
            finally:
                try:
                    os.unlink(path)
                except OSError:
                    pass

            if not text:
                print("Didn't catch that — try again.")
                continue
            print(f"You said: {text}")
            agent.handle(text, speak_output=not args.no_speak)


def _news(args: argparse.Namespace) -> int:
    import time

    from .config import Config
    from .news import DEFAULT_SOURCES, NewsMonitor, NewsStore, sources_from_env

    config = Config()
    sources = sources_from_env() or DEFAULT_SOURCES
    monitor = NewsMonitor(
        sources,
        NewsStore(config.home / "news_state.json"),
    )

    def fetch():
        return monitor.fetch_new()

    def render(items):
        if args.json:
            return json.dumps(
                [
                    {
                        "source": item.source,
                        "title": item.title,
                        "url": item.url,
                        "published": item.published,
                    }
                    for item in items
                ],
                ensure_ascii=False,
            )
        return monitor.digest(items)

    items = fetch()
    print(render(items))
    if not args.watch:
        return 0
    try:
        while True:
            time.sleep(max(1, args.interval))
            items = fetch()
            print(render(items))
    except KeyboardInterrupt:
        print("\nStopped.")
        return 0


def _health(args: argparse.Namespace) -> int:
    from .health import HealthData, HealthSpecialist, build_health_report

    if not args.file:
        print("Usage: python -m jarvis health --file metrics.csv [--out report.pdf]")
        print("File format: CSV with columns date,metric,value (or a JSON list).")
        return 1
    path = Path(args.file).expanduser()
    if not path.exists():
        print(f"No such file: {path}")
        return 1
    summaries = HealthData(path).summarize()
    if not summaries:
        print("No numeric metrics found in that file.")
        return 1

    lines = [f"Metrics from {path.name}:"]
    for summary in summaries:
        lines.append(
            f"• {summary.metric}: latest {summary.latest:g}, average {summary.average:g}, "
            f"range {summary.minimum:g}–{summary.maximum:g} (n={summary.count}, change {summary.change:+.2f})"
        )
    print("\n".join(lines))

    if args.out:
        try:
            saved = build_health_report(path, args.out, days=args.days)
        except (OSError, ValueError) as exc:
            print(f"Could not write PDF: {exc}")
            return 1
        print(f"\nPDF written to {saved}")
        if not args.no_speak:
            from .tts import speak

            spoken = HealthSpecialist()._spoken_summary(summaries) + f" Saved to {saved}."
            speak(spoken, enabled=True)
    return 0


def _ui(args: argparse.Namespace) -> int:
    from .ui import serve

    return serve(port=args.port, host=args.host, open_browser=not args.no_browser)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    parser = argparse.ArgumentParser(
        prog="jarvis",
        description="Local-first voice assistant core (milestone 1).",
        epilog="Subcommands: doctor (environment check), listen (wake-word loop), news (publisher digest), health (metric report), ui (local web console).",
    )
    parser.add_argument("text", nargs="*", help="One-shot command, e.g. \"volume down\"")
    parser.add_argument("--no-speak", action="store_true", help="Disable spoken feedback")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation prompts")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    parser.add_argument("--watch", action="store_true", help="Keep polling (news command)")
    parser.add_argument(
        "--interval",
        type=int,
        default=3600,
        help="Seconds between polls in watch mode (default 3600)",
    )
    parser.add_argument("--file", dest="file", default=None, help="Health data file for the health command")
    parser.add_argument("--out", default=None, help="PDF output path for the health command")
    parser.add_argument("--days", type=int, default=None, help="Limit the health report to the last N days")
    parser.add_argument("--port", type=int, default=8765, help="Port for the ui command (default 8765)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address for the ui command (default 127.0.0.1)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser for the ui command")

    # Subcommands are detected before argparse, but only when the token stands
    # alone (or is followed solely by flags), so "listen to music" stays a
    # free-text command.
    command = None
    if argv and argv[0] in {"doctor", "listen", "ask", "news", "health", "ui"}:
        # A subcommand must be followed by flags only, so "listen to music" or
        # "health check my sleep" stay free-text commands.
        if len(argv) == 1 or argv[1].startswith("-"):
            command = argv.pop(0)

    args = parser.parse_args(argv)

    if command == "doctor":
        return doctor.run()
    if command == "listen":
        return _listen(args)
    if command == "health":
        return _health(args)
    if command == "ui":
        return _ui(args)

    agent = Orchestrator(Config())
    if command == "news":
        return _news(args)
    if command == "ask":
        query = " ".join(args.text)
        if not query:
            print('Usage: python -m jarvis ask "<question>"')
            return 2
        return _run_once(agent, query, args)
    if args.text:
        return _run_once(agent, " ".join(args.text), args)

    print("Jarvis (local core). Type a command; 'quit' to exit.")
    while True:
        try:
            line = input("> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if line.strip().lower() in {"quit", "exit"}:
            break
        if not line.strip():
            continue
        agent.handle(line, speak_output=not args.no_speak, assume_yes=args.yes)

    return 0


if __name__ == "__main__":
    sys.exit(main())
