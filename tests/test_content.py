"""Content-planning and footage-inventory tests (no network)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from jarvis import content
from jarvis.content import build_character_series, build_matchup_matrix, find_character, suggest_series_metadata
from jarvis.footage import inventory


class CharacterPlanTests(unittest.TestCase):
    def test_find_character_aliases(self) -> None:
        found = find_character("Leo Kleisen")
        self.assertIsNotNone(found)
        self.assertEqual(found[1]["name"], "Leo")

    def test_series_structure(self) -> None:
        plans = build_character_series("Leo")
        self.assertEqual(len(plans), 5)
        self.assertIn("Fundamentals", plans[0].title)
        self.assertIn("Climbing", plans[3].title)
        self.assertTrue(all(plan.sections for plan in plans))

    def test_matchup_template(self) -> None:
        table = build_matchup_matrix(["Kazuya", "Jin"])
        self.assertIn("| Kazuya |", table)
        self.assertIn("| Jin |", table)

    def test_metadata(self) -> None:
        meta = suggest_series_metadata("Leo")
        self.assertTrue(meta["titles"])
        self.assertIn("Tekken 8", meta["tags"])


class FootageTests(unittest.TestCase):
    def test_inventory_lists_video_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "rank_match.mp4").write_bytes(b"x" * 1000)
            Path(directory, "notes.txt").write_text("ignore me")
            clips = inventory(directory)
        self.assertEqual(len(clips), 1)
        self.assertEqual(clips[0].path.endswith("rank_match.mp4"), True)
        self.assertEqual(clips[0].size_bytes, 1000)

    def test_inventory_missing_directory(self) -> None:
        with self.assertRaises(ValueError):
            inventory("/definitely/not/a/directory")


if __name__ == "__main__":
    unittest.main()
