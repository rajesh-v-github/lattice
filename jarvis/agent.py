"""The agent loop: parse → policy → execute → audit → speak."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from . import audit as audit_module
from .actions import windows
from .config import Config
from .intent import Intent, parse
from .policy import is_guarded
from .tts import speak

HELP_TEXT = (
    "I can control volume, media, apps, the screen lock, and timers, "
    "and answer basic system questions. Say 'help' anytime."
)


@dataclass
class Response:
    text: str
    intent: Intent
    ok: bool
    executed: bool


class LocalAgent:
    def __init__(self, config: Config | None = None, audit: audit_module.AuditLog | None = None):
        self.config = config or Config()
        self.audit = audit or audit_module.AuditLog(self.config.audit_path)
        self._timers: dict[str, threading.Timer] = {}

    # ------------------------------------------------------------ public ---

    def respond(
        self,
        text: str,
        speak_output: bool | None = None,
        assume_yes: bool | None = None,
    ) -> Response:
        intent = parse(text)
        say = self.config.speak if speak_output is None else speak_output
        yes = self.config.assume_yes if assume_yes is None else assume_yes

        if intent.action == "help":
            response = Response(HELP_TEXT, intent, True, False)
        elif intent.action == "unknown":
            response = Response(
                "I'm not sure how to do that yet. Try 'volume up', "
                "'lock the screen', or 'battery'.",
                intent,
                False,
                False,
            )
        elif is_guarded(intent.action) and not yes:
            response = Response(
                "That action needs your explicit confirmation before it runs.",
                intent,
                False,
                False,
            )
        else:
            response = self._execute(intent)

        self.audit.append(
            input=text,
            action=intent.action,
            args=intent.args,
            executed=response.executed,
            ok=response.ok,
            message=response.text,
            confirmations_bypassed=bool(yes and is_guarded(intent.action)),
        )
        if say and response.text:
            speak(response.text, enabled=True)
        return response

    # ----------------------------------------------------------- internal ---

    def _execute(self, intent: Intent) -> Response:
        action = intent.action
        args = intent.args

        if action == "volume_up":
            result = windows.adjust_volume(+5)
        elif action == "volume_down":
            result = windows.adjust_volume(-5)
        elif action == "volume_set":
            result = windows.set_volume(int(args.get("level", 50)))
        elif action == "mute":
            result = windows.mute()
        elif action == "unmute":
            result = windows.unmute()
        elif action in {"media_play", "media_pause", "media_next", "media_previous"}:
            result = windows.media_key(action)
        elif action == "launch_app":
            result = windows.launch_app(str(args.get("app", "")))
        elif action == "lock_screen":
            result = windows.lock_screen()
        elif action == "timer":
            result = self._start_timer(int(args.get("seconds", 60)))
        elif action == "battery":
            result = windows.battery()
        elif action == "disk":
            result = windows.disk()
        elif action == "memory":
            result = windows.memory()
        elif action == "cpu":
            result = windows.cpu()
        elif action == "system_summary":
            result = windows.system_summary()
        else:
            result = windows.ActionResult(False, f"Unhandled action: {action}")

        return Response(result.message, intent, result.ok, result.ok)

    def _start_timer(self, seconds: int) -> windows.ActionResult:
        seconds = max(1, int(seconds))
        label = self._format_duration(seconds)
        timer = threading.Timer(seconds, self._announce_timer_finished, args=(label,))
        timer.daemon = True
        timer.start()
        self._timers[label] = timer
        return windows.ActionResult(True, f"Timer set for {label}.")

    def _announce_timer_finished(self, label: str) -> None:
        self.audit.append(event="timer_finished", label=label)
        speak(f"Timer finished ({label}).", enabled=True)

    @staticmethod
    def _format_duration(seconds: int) -> str:
        if seconds < 60:
            return f"{seconds} second{'s' if seconds != 1 else ''}"
        minutes, rest = divmod(seconds, 60)
        if minutes < 60:
            return f"{minutes} minute{'s' if minutes != 1 else ''}" + (
                f" {rest} second{'s' if rest != 1 else ''}" if rest else ""
            )
        hours, minutes = divmod(minutes, 60)
        return f"{hours} hour{'s' if hours != 1 else ''}" + (
            f" {minutes} minute{'s' if minutes != 1 else ''}" if minutes else ""
        )
