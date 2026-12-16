"""Unit tests for the deterministic intent layer."""

from __future__ import annotations

import unittest

from jarvis.intent import parse
from jarvis.policy import is_guarded


class IntentParsingTests(unittest.TestCase):
    def assert_action(self, text: str, action: str, args: dict | None = None) -> None:
        intent = parse(text)
        self.assertEqual(intent.action, action, f"for: {text!r}")
        if args is not None:
            self.assertEqual(intent.args, args, f"for: {text!r}")

    # volume ---------------------------------------------------------
    def test_volume_up(self) -> None:
        self.assert_action("volume up", "volume_up")
        self.assert_action("turn the volume up", "volume_up")
        self.assert_action("make it louder", "volume_up")

    def test_volume_down(self) -> None:
        self.assert_action("volume down", "volume_down")
        self.assert_action("turn it down", "volume_down")
        self.assert_action("quieter", "volume_down")

    def test_volume_set(self) -> None:
        self.assert_action("set volume to 45", "volume_set", {"level": 45})
        self.assert_action("volume 150", "volume_set", {"level": 100})
        self.assert_action("mute the volume", "mute")

    # media ----------------------------------------------------------
    def test_media(self) -> None:
        self.assert_action("play", "media_play")
        self.assert_action("resume", "media_play")
        self.assert_action("pause", "media_pause")
        self.assert_action("stop the music", "media_pause")
        self.assert_action("next song", "media_next")
        self.assert_action("previous track", "media_previous")

    # apps -----------------------------------------------------------
    def test_launch_app(self) -> None:
        self.assert_action("open notepad", "launch_app", {"app": "notepad.exe"})
        self.assert_action("launch calculator", "launch_app", {"app": "calc.exe"})
        self.assert_action("open settings", "launch_app", {"app": "ms-settings:"})
        self.assert_action("start visual studio code", "launch_app", {"app": "code.exe"})
        self.assert_action("open the window", "unknown")

    # screen / timers ------------------------------------------------
    def test_lock_and_timer(self) -> None:
        self.assert_action("lock the screen", "lock_screen")
        self.assert_action("lock laptop", "lock_screen")
        self.assert_action("set a timer for 3 minutes", "timer", {"seconds": 180})
        self.assert_action("timer 90 seconds", "timer", {"seconds": 90})

    # system queries --------------------------------------------------
    def test_system_queries(self) -> None:
        self.assert_action("battery", "battery")
        self.assert_action("how much disk space is left", "disk")
        self.assert_action("how much memory am I using", "memory")
        self.assert_action("cpu load", "cpu")
        self.assert_action("how is my laptop", "system_summary")
        self.assert_action("system health", "system_summary")

    # misc ------------------------------------------------------------
    def test_help_and_unknown(self) -> None:
        self.assert_action("what can you do", "help")
        self.assert_action("tell me a joke", "unknown")
        self.assert_action("stop", "unknown")

    def test_policy(self) -> None:
        self.assertFalse(is_guarded("volume_up"))
        self.assertFalse(is_guarded("lock_screen"))


if __name__ == "__main__":
    unittest.main()
