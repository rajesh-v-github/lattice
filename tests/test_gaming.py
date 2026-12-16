"""Gaming knowledge-base and video-planning tests (no network)."""

from __future__ import annotations

import unittest
from unittest import mock

from jarvis import gaming
from jarvis.gaming import GamingSpecialist, build_video_outline, find_game, find_platform, suggest_tags


class KnowledgeTests(unittest.TestCase):
    def test_find_game(self) -> None:
        self.assertEqual(find_game("Tekken 8")["title"], "Tekken 8")
        self.assertEqual(find_game("gta v")["title"], "Grand Theft Auto V")
        self.assertIsNone(find_game("Halo Infinite"))

    def test_platforms(self) -> None:
        self.assertEqual(find_platform("Xbox Series X")["year"], 2020)
        self.assertIsNone(find_platform("PlayStation 6")["year"])

    def test_outline(self) -> None:
        outline = build_video_outline("Tekken 8", platform="PlayStation 5")
        self.assertIn("Working title: Tekken 8", outline)
        self.assertIn("PlayStation 5", outline)
        self.assertIn("Suggested tags", outline)

    def test_tags(self) -> None:
        tags = suggest_tags("Tekken 8", "Xbox Series X")
        self.assertIn("Tekken 8", tags)
        self.assertIn("fighting", tags)


class SpecialistTests(unittest.TestCase):
    def test_routing(self) -> None:
        specialist = GamingSpecialist()
        self.assertTrue(specialist.handles("what platforms is Tekken 8 on"))
        self.assertTrue(specialist.handles("Xbox Series X specs"))
        self.assertTrue(specialist.handles("help me make a video about GTA V"))
        self.assertFalse(specialist.handles("search for Tekken 8 news"))
        self.assertFalse(specialist.handles("what is the weather"))

    def test_game_response(self) -> None:
        specialist = GamingSpecialist()
        response = specialist.execute("tell me about Tekken Trilogy", speak_output=False)
        self.assertIn("PlayStation 2", response.text)
        self.assertIn("2005", response.text)

    def test_platform_response(self) -> None:
        specialist = GamingSpecialist()
        response = specialist.execute("Xbox Series S", speak_output=False)
        self.assertIn("digital-first", response.text)

    def test_video_outline(self) -> None:
        specialist = GamingSpecialist()
        response = specialist.execute("help me make a video about GTA V", speak_output=False)
        self.assertIn("Working title", response.text)
        self.assertIn("Hook", response.text)

    def test_channel_with_fake_client(self) -> None:
        from jarvis import youtube

        class FakeYouTube:
            def channel(self, channel_id):
                return youtube.Channel(
                    channel_id=channel_id,
                    name="My Channel",
                    subscribers=12000,
                    video_count=87,
                    url=f"https://www.youtube.com/channel/{channel_id}",
                )

            def channel_videos(self, channel_id, max_results=10):
                return [
                    youtube.Video(
                        video_id="abc",
                        title="Latest upload",
                        channel_title="My Channel",
                        published="2026-12-01T10:00:00+05:30",
                    )
                ]

        specialist = GamingSpecialist(channel_id="UC123", youtube_client=FakeYouTube())
        response = specialist.execute("show my channel", speak_output=False)
        self.assertIn("My Channel", response.text)
        self.assertIn("12000", response.text)

    def test_guide_series(self) -> None:
        specialist = GamingSpecialist()
        response = specialist.execute("build a guide series for Leo in rank mode", speak_output=False)
        self.assertEqual(response.specialist, "gaming")
        self.assertIn("Fundamentals", response.text)
        self.assertIn("matchup", response.text.lower())

    def test_footage_inventory(self) -> None:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "round3.mp4").write_bytes(b"x" * 100)
            specialist = GamingSpecialist()
            response = specialist.execute(
                f"inventory my videos in {directory}", speak_output=False
            )
        self.assertIn("round3.mp4", response.text)

    def test_channel_without_config(self) -> None:
        specialist = GamingSpecialist(channel_id=None)
        response = specialist.execute("show my channel", speak_output=False)
        self.assertIn("JARVIS_YOUTUBE_CHANNEL_ID", response.text)


if __name__ == "__main__":
    unittest.main()
