"""CLI behavior tests: subcommand detection and plain text commands."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import unittest

from jarvis.__main__ import main

HAS_AUDIO_STACK = importlib.util.find_spec("sounddevice") is not None
HAS_PSUTIL = importlib.util.find_spec("psutil") is not None


class CliTests(unittest.TestCase):
    def run_main(self, argv: list[str]) -> tuple[int, str]:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = main(argv)
        return code, buffer.getvalue()

    def test_doctor_subcommand(self) -> None:
        code, output = self.run_main(["doctor"])
        self.assertIn("Jarvis environment check", output)
        # doctor exits 1 only when psutil — the single required package — is
        # absent; optional pieces (voice, astrology, footage) never fail it.
        self.assertEqual(code, 0 if HAS_PSUTIL else 1)

    @unittest.skipIf(HAS_AUDIO_STACK, "audio stack installed; listen would run for real")
    def test_listen_alone_is_subcommand(self) -> None:
        # In the test environment the optional audio packages are absent, so
        # listen exits with a helpful message instead of treating "listen"
        # as a text command.
        code, output = self.run_main(["listen"])
        self.assertEqual(code, 1)
        self.assertIn("Voice pipeline unavailable", output)

    def test_text_command_starting_with_subcommand_word(self) -> None:
        code, output = self.run_main(["listen", "to", "the", "radio"])
        self.assertEqual(code, 0)
        self.assertIn("not sure how to do that", output)

    def test_text_command(self) -> None:
        code, output = self.run_main(["volume", "up"])
        self.assertEqual(code, 0)
        self.assertTrue(output.strip())


if __name__ == "__main__":
    unittest.main()
