"""Jyotisha mapping and routing tests (no ephemeris required)."""

from __future__ import annotations

import datetime as dt
import math
import unittest
from types import SimpleNamespace

from jarvis import astro_data
from jarvis import jyotisha
from jarvis.jyotisha import AstrologySpecialist, life_path_number, nakshatra_from_longitude, rashi_from_longitude


class MappingTests(unittest.TestCase):
    def test_rashi_boundaries(self) -> None:
        self.assertEqual(rashi_from_longitude(0)["sanskrit"], "Mesha")
        self.assertEqual(rashi_from_longitude(30)["sanskrit"], "Vrishabha")
        self.assertEqual(rashi_from_longitude(359.9)["sanskrit"], "Meena")
        self.assertEqual(rashi_from_longitude(360)["sanskrit"], "Mesha")

    def test_nakshatra_boundaries(self) -> None:
        self.assertEqual(nakshatra_from_longitude(0)["sanskrit"], "Ashwini")
        self.assertEqual(nakshatra_from_longitude(13.4)["sanskrit"], "Bharani")
        self.assertEqual(nakshatra_from_longitude(359.9)["sanskrit"], "Revati")

    def test_numerology(self) -> None:
        self.assertEqual(life_path_number(1990, 5, 15), 3)
        self.assertEqual(life_path_number(2000, 1, 1), 4)


class SpecialistTests(unittest.TestCase):
    def test_routing(self) -> None:
        specialist = AstrologySpecialist()
        self.assertTrue(specialist.handles("what is my rashi"))
        self.assertTrue(specialist.handles("navagraha positions today"))
        self.assertTrue(specialist.handles("వాస్తు విషయం"))
        self.assertFalse(specialist.handles("weather in Hyderabad"))
        self.assertFalse(specialist.handles("search for astrology news"))

    def test_personal_sign_asks_for_date(self) -> None:
        specialist = AstrologySpecialist()
        response = specialist.execute("what is my rashi", speak_output=False)
        self.assertIn("birth date", response.text)
        self.assertTrue(response.ok)

    def test_numerology_without_date(self) -> None:
        specialist = AstrologySpecialist()
        response = specialist.execute("numerology", speak_output=False)
        self.assertIn("Life Path Number", response.text)

    def test_vaastu(self) -> None:
        specialist = AstrologySpecialist()
        response = specialist.execute("vaastu tips", speak_output=False)
        self.assertIn("North East", response.text)


class FakeEphemeris:
    """Minimal stand-in for the ephem module (bodies are classes)."""

    class _Body:
        def __init__(self, longitude_deg=0.0):
            self.longitude_deg = longitude_deg

        def compute(self, when):
            self.longitude = self.longitude_deg
            return self

    def __init__(self, **longitudes):
        for name, value in longitudes.items():
            body_cls = type(
                f"Body_{name}",
                (self._Body,),
                {"__init__": lambda self, v=value, base=self._Body: base.__init__(self, v)},
            )
            setattr(self, name[0].upper() + name[1:], body_cls)


class PositionsTests(unittest.TestCase):
    def test_positions_with_fake_ephemeris(self) -> None:
        fake = FakeEphemeris(Sun=12.0, Moon=150.0, Mercury=30.0, Venus=60.0, Mars=90.0, Jupiter=180.0, Saturn=240.0)
        data = astro_data.planet_positions(dt.datetime(2026, 1, 1), module=fake)
        self.assertAlmostEqual(data["positions"]["Sun"], 12.0)
        self.assertEqual(data["tithi"], 12)  # 138° elongation -> 11 full tithis + 1
        self.assertFalse(data["retrograde"])

    @unittest.skipIf(astro_data.ephem_available(), "ephem installed; positions computable")
    def test_positions_require_ephem(self) -> None:
        with self.assertRaises(astro_data.AstroDataError):
            astro_data.planet_positions(dt.datetime(2026, 1, 1), module=None)


if __name__ == "__main__":
    unittest.main()
