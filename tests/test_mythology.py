"""Mythology lookup and routing tests (no network)."""

from __future__ import annotations

import unittest

from jarvis import mythology
from jarvis.mythology import MythologySpecialist


class LookupTests(unittest.TestCase):
    def test_find_entity(self) -> None:
        specialist = MythologySpecialist()
        self.assertIn("Trimurti", mythology.DEVATAS["Brahma"]["summary"])
        self.assertIn("Ramayana", mythology.ASURAS["Ravana"]["summary"])
        self.assertIn("Narasimha", mythology.DEVOTEES["Prahlada"]["summary"])

    def test_routing(self) -> None:
        specialist = MythologySpecialist()
        self.assertTrue(specialist.handles("tell me about Krishna"))
        self.assertTrue(specialist.handles("who is Ravana"))
        self.assertTrue(specialist.handles("మహాభారతం విషయంలో మాట్లాడు"))
        self.assertTrue(specialist.handles("dashavatara"))
        self.assertFalse(specialist.handles("weather today"))
        self.assertFalse(specialist.handles("search for mythology articles"))

    def test_epic_response(self) -> None:
        specialist = MythologySpecialist()
        response = specialist.execute("explain the Ramayana", speak_output=False)
        self.assertEqual(response.specialist, "mythology")
        self.assertIn("Ramayana", response.text)
        self.assertTrue(response.ok)

    def test_entity_response(self) -> None:
        specialist = MythologySpecialist()
        response = specialist.execute("tell me about Hanuman", speak_output=False)
        self.assertIn("Hanuman", response.text)
        self.assertIn("Rama", response.text)

    def test_avatar_list(self) -> None:
        specialist = MythologySpecialist()
        response = specialist.execute("list the avatars", speak_output=False)
        self.assertIn("Matsya", response.text)
        self.assertIn("Kalki", response.text)

    def test_theme_response(self) -> None:
        specialist = MythologySpecialist()
        response = specialist.execute("what is dharma", speak_output=False)
        self.assertIn("righteousness", response.text.lower())

    def test_fallback(self) -> None:
        specialist = MythologySpecialist()
        response = specialist.execute("tell me about the tooth fairy", speak_output=False)
        self.assertIn("curated entry", response.text)


if __name__ == "__main__":
    unittest.main()
