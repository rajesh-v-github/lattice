"""LLM endpoint configuration tests (no network)."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from jarvis import llm


class LlmConfigTests(unittest.TestCase):
    def test_disabled_without_base_url(self) -> None:
        with mock.patch.dict(os.environ, {"JARVIS_LLM_BASE_URL": ""}):
            self.assertFalse(llm.available())
            self.assertIsNone(llm.chat("system", "user"))

    def test_endpoint_config(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "JARVIS_LLM_BASE_URL": "http://127.0.0.1:11434/v1/",
                "JARVIS_LLM_MODEL": "qwen3:4b",
                "JARVIS_LLM_API_KEY": "secret",
            },
        ):
            base, model, key = llm.endpoint_config()
        self.assertEqual(base, "http://127.0.0.1:11434/v1")
        self.assertEqual(model, "qwen3:4b")
        self.assertEqual(key, "secret")


if __name__ == "__main__":
    unittest.main()
