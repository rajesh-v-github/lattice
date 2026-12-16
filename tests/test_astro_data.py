"""Unit tests for ephemeris helpers (no network, no ephem required)."""

from __future__ import annotations

import math
import unittest
from types import SimpleNamespace

from jarvis import astro_data


class AngleConversionTests(unittest.TestCase):
    def test_parse_angle(self) -> None:
        self.assertAlmostEqual(astro_data._parse_angle("18:45:58.77"), 18 + 45 / 60 + 58.77 / 3600)
        self.assertAlmostEqual(astro_data._parse_angle("-23:01:02"), -(23 + 1 / 60 + 2 / 3600))
        self.assertAlmostEqual(astro_data._parse_angle("12.5"), 12.5)

    def test_ecliptic_longitude_known_points(self) -> None:
        def body(ra_hours, dec_deg):
            return SimpleNamespace(ra=ra_hours, dec=dec_deg)

        # Vernal equinox: RA 0h, Dec 0 -> 0 degrees.
        self.assertAlmostEqual(astro_data._ecliptic_longitude(body(0, 0)), 0.0, places=6)
        # RA 6h (90 deg), Dec 0 -> 90 degrees.
        self.assertAlmostEqual(astro_data._ecliptic_longitude(body(6, 0)), 90.0, places=6)
        # RA 12h (180 deg), Dec 0 -> 180 degrees.
        self.assertAlmostEqual(astro_data._ecliptic_longitude(body(12, 0)), 180.0, places=6)


if __name__ == "__main__":
    unittest.main()
