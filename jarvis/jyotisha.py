"""Jyotisha specialist: astrology knowledge, live positions, numerology, vaastu.

Scope and honesty notes:
- Facts about the traditional framework (signs, nakshatras, grahas, numerology,
  vaastu associations) come from curated tables below. Interpretations vary by
  school and region; answers say so rather than pretending to one universal rule.
- Live positions are astronomical (geocentric ecliptic longitude), not
  predictions. A single "good/bad time" verdict is not computed; the agent
  explains the relevant traditional factors and what the data actually shows.
- Nothing here is medical, legal, or financial advice. Users remain responsible
  for decisions; the agent presents information, not commands.
"""

from __future__ import annotations

import datetime as dt
import re

from . import astro_data
from .config import Config
from .delegation import DelegatedResponse

TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")

RASHIS = [
    {"sanskrit": "Mesha", "telugu": "మేష", "element": "fire", "ruler": "Mars"},
    {"sanskrit": "Vrishabha", "telugu": "వృషభ", "element": "earth", "ruler": "Venus"},
    {"sanskrit": "Mithuna", "telugu": "మితుము", "element": "air", "ruler": "Mercury"},
    {"sanskrit": "Karka", "telugu": "కర్క", "element": "water", "ruler": "Moon"},
    {"sanskrit": "Simha", "telugu": "సింహ", "element": "fire", "ruler": "Sun"},
    {"sanskrit": "Kanya", "telugu": "కన్య", "element": "earth", "ruler": "Mercury"},
    {"sanskrit": "Tula", "telugu": "తుల", "element": "air", "ruler": "Venus"},
    {"sanskrit": "Vrishchika", "telugu": "వృశ్చిక", "element": "water", "ruler": "Mars"},
    {"sanskrit": "Dhanu", "telugu": "ధనురు", "element": "fire", "ruler": "Jupiter"},
    {"sanskrit": "Makara", "telugu": "మకర", "element": "earth", "ruler": "Saturn"},
    {"sanskrit": "Kumbha", "telugu": "కుంభ", "element": "air", "ruler": "Saturn"},
    {"sanskrit": "Meena", "telugu": "మీన", "element": "water", "ruler": "Jupiter"},
]

NAKSHATRAS = [
    {"sanskrit": "Ashwini", "telugu": "అశ్విని"},
    {"sanskrit": "Bharani", "telugu": "భరణి"},
    {"sanskrit": "Krittika", "telugu": "కృతిక"},
    {"sanskrit": "Rohini", "telugu": "రోహిని"},
    {"sanskrit": "Mrigashira", "telugu": "మృగశిర"},
    {"sanskrit": "Ardra", "telugu": "అర్ద్ర"},
    {"sanskrit": "Punarvasu", "telugu": "పునర్వసు"},
    {"sanskrit": "Pushya", "telugu": "పుష్య"},
    {"sanskrit": "Ashlesha", "telugu": "అష్లేష"},
    {"sanskrit": "Magha", "telugu": "మాఘ"},
    {"sanskrit": "Purva Phalguni", "telugu": "పూర్వ ఫాల్గుని"},
    {"sanskrit": "Uttara Phalguni", "telugu": "ఉత్తర ఫాల్గుని"},
    {"sanskrit": "Hasta", "telugu": "హస్త"},
    {"sanskrit": "Chitra", "telugu": "చిత్ర"},
    {"sanskrit": "Swati", "telugu": "స్వాతి"},
    {"sanskrit": "Vishakha", "telugu": "విశాఖ"},
    {"sanskrit": "Anuradha", "telugu": "అనురాధ"},
    {"sanskrit": "Jyeshtha", "telugu": "జ్యేష్ఠ"},
    {"sanskrit": "Mula", "telugu": "మూల"},
    {"sanskrit": "Purva Ashadha", "telugu": "పూర్వ ఆషాద"},
    {"sanskrit": "Uttara Ashadha", "telugu": "ఉత్తర ఆషాద"},
    {"sanskrit": "Shravana", "telugu": "శ్రావణ"},
    {"sanskrit": "Dhanishta", "telugu": "ధనిష్ఠ"},
    {"sanskrit": "Shatabhisha", "telugu": "శతభిష"},
    {"sanskrit": "Purva Bhadrapada", "telugu": "పూర్వ భాద్రపద"},
    {"sanskrit": "Uttara Bhadrapada", "telugu": "ఉత్తర భాద్రపద"},
    {"sanskrit": "Revati", "telugu": "రేవతి"},
]

NAVAGRAHAS = [
    {"key": "Sun", "sanskrit": "Surya", "telugu": "ఉడయితుడు", "weekday": "Sunday"},
    {"key": "Moon", "sanskrit": "Chandra", "telugu": "చంద్ర", "weekday": "Monday"},
    {"key": "Mars", "sanskrit": "Mangala", "telugu": "మంగళ", "weekday": "Tuesday"},
    {"key": "Mercury", "sanskrit": "Budha", "telugu": "బుధ", "weekday": "Wednesday"},
    {"key": "Jupiter", "sanskrit": "Guru", "telugu": "గురు", "weekday": "Thursday"},
    {"key": "Venus", "sanskrit": "Shukra", "telugu": "శుక్ర", "weekday": "Friday"},
    {"key": "Saturn", "sanskrit": "Shani", "telugu": "శని", "weekday": "Saturday"},
    {"key": "Rahu", "sanskrit": "Rahu", "telugu": "రాహు", "weekday": "—"},
    {"key": "Ketu", "sanskrit": "Ketu", "telugu": "కేతు", "weekday": "—"},
]
NAVAGRAHA_BY_KEY = {entry["key"]: entry for entry in NAVAGRAHAS}

NUMBER_MEANINGS = {
    1: "leadership, initiative, independence",
    2: "partnership, sensitivity, cooperation",
    3: "expression, creativity, sociability",
    4: "stability, discipline, structure",
    5: "change, freedom, adaptability",
    6: "responsibility, care, harmony",
    7: "introspection, analysis, spirituality",
    8: "authority, material organization, ambition",
    9: "compassion, completion, humanitarian outlook",
}

VAASTU_DIRECTIONS = [
    {"direction": "North East", "telugu": "పూర్వ దిక్ నడుగు", "element": "water", "common": "entrance, prayer or meditation space"},
    {"direction": "East", "telugu": "తూర్పు దిక్ నడుగు", "element": "air", "common": "windows, morning light"},
    {"direction": "South East", "telugu": "దక్షిణ తూర్పు", "element": "fire", "common": "kitchen, heat sources"},
    {"direction": "North", "telugu": "వాయవ్య దిక్ నడుగు", "element": "—", "common": "storage, ventilation"},
    {"direction": "South West", "telugu": "దక్షిణ పశ్చిమ", "element": "earth", "common": "master bedroom, heavy storage"},
    {"direction": "West", "telugu": "పశ్చిమ దిక్ నడుగు", "element": "—", "common": "doors, social areas"},
    {"direction": "North West", "telugu": "పశ్చిమ ఉత్తర", "element": "air", "common": "guest room, movement"},
]

PATTERNS = (
    r"\bnavagraha",
    r"\bplanetary\s+position",
    r"\bwhere\s+are\s+the\s+planets",
    r"\btransit",
    r"\bcurrent\s+positions?\b",
    r"\bhoroscope\b",
    r"\bjathaka\b",
    r"\bpanchang\b",
    r"\bmuhurta\b",
    r"\brashi\b",
    r"\bnakshatra\b",
    r"\bvaastu\b",
    r"\bnumerology\b",
    r"\blife\s+path\b",
    r"\bmy\s+(?:sun|moon)\s+sign\b",
    r"\bజాతక",
    r"\bవాస్తు",
    r"\bనక్షత్ర",
    r"\bరాశి",
    r"\bముహూరు",
    r"\bగ్రహాల",
    r"\bసంఖ్య",
    r"\bజన్మ",
    r"\bపంచాంగం",
)


def rashi_from_longitude(longitude: float) -> dict:
    """Map ecliptic longitude (degrees) to a rashi (0° = Mesha)."""
    index = int((longitude % 360) // 30) % 12
    return RASHIS[index]


def nakshatra_from_longitude(longitude: float) -> dict:
    """Map ecliptic longitude to one of the 27 nakshatras."""
    step = 360 / 27
    index = int((longitude % 360) // step) % 27
    return NAKSHATRAS[index]


def reduce_number(value: int) -> int:
    while value > 9:
        value = sum(int(digit) for digit in str(value))
    return value


def life_path_number(year: int, month: int, day: int) -> int:
    return reduce_number(year + month + day)


class AstrologySpecialist:
    """Answers position, sign, numerology and vaastu questions."""

    name = "astrology"

    def __init__(self, config: Config | None = None, data_provider=None):
        self.config = config or Config()
        self._data = data_provider or astro_data.planet_positions

    # -------------------------------------------------------------- routing --

    def handles(self, text: str) -> bool:
        lowered = (text or "").lower()
        return any(re.search(pattern, lowered) for pattern in PATTERNS)

    # ------------------------------------------------------------- interface --

    def execute(self, text: str, speak_output: bool = False, assume_yes: bool = False) -> DelegatedResponse:
        lowered = (text or "").lower()
        try:
            if self._asks_positions(lowered):
                return self._positions_response(text)
            if self._asks_personal_sign(lowered):
                return self._personal_response(text)
            if self._asks_numerology(lowered):
                return self._numerology_response(text)
            if self._asks_vaastu(lowered):
                return self._vaastu_response()
            return self._knowledge_response(lowered)
        except astro_data.AstroDataError as exc:
            return DelegatedResponse(
                f"Astronomical data unavailable: {exc}",
                False,
                False,
                self.name,
                "astrology",
            )
        except Exception as exc:
            return DelegatedResponse(
                f"Could not answer that: {exc}",
                False,
                False,
                self.name,
                "astrology",
            )

    # ------------------------------------------------------------ branches ---

    def _asks_positions(self, lowered: str) -> bool:
        return any(
            token in lowered
            for token in (
                "position",
                "navagraha",
                "planet",
                "transit",
                "current",
                "గ్రహ",
                "స్థానం",
            )
        )

    def _asks_personal_sign(self, lowered: str) -> bool:
        return any(
            token in lowered
            for token in ("my rashi", "my sun", "my moon", "moon sign", "sun sign", "janma", "జన్మ రాశి")
        )

    def _asks_numerology(self, lowered: str) -> bool:
        return any(token in lowered for token in ("numerology", "life path", "సంఖ్య"))

    def _asks_vaastu(self, lowered: str) -> bool:
        return "vaastu" in lowered or "వాస్తు" in lowered

    # -------------------------------------------------------------- answers --

    def _positions_response(self, text: str) -> DelegatedResponse:
        data = self._data(dt.datetime.utcnow())
        positions = data["positions"]
        heading = (
            "గ్రహ స్థానాలు (planetary positions):"
            if TELUGU_RE.search(text)
            else "Current planetary positions (geocentric ecliptic longitude):"
        )
        lines = [heading]
        for name in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
            entry = NAVAGRAHA_BY_KEY[name]
            rashi = rashi_from_longitude(positions[name])
            retrograde = " · retrograde" if data.get("retrograde", {}).get(name) else ""
            lines.append(
                f"• {entry['sanskrit']} ({entry['telugu']}) — "
                f"{rashi['sanskrit']} ({rashi['telugu']}) {positions[name]:.1f}°{retrograde}"
            )
        moon_ns = nakshatra_from_longitude(positions["Moon"])
        lines.append(f"Moon's nakshatra: {moon_ns['sanskrit']} ({moon_ns['telugu']}).")
        lines.append(f"Tithi: {data['tithi']} of 15 (approximate).")
        lines.append("Note: Rahu/Ketu (nodes) are not included; symbolic timing varies by school.")
        return DelegatedResponse("\n".join(lines), True, True, self.name, "positions")

    def _personal_response(self, text: str) -> DelegatedResponse:
        match = re.search(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", text)
        time_match = re.search(r"\b(\d{1,2}):(\d{2})\b", text)
        if not match:
            return DelegatedResponse(
                "I can compute your sign if you share your birth date (YYYY-MM-DD). "
                "Sun sign needs only the date; Moon sign also needs the birth time.",
                True,
                False,
                self.name,
                "astrology",
            )
        try:
            birth = dt.datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return DelegatedResponse("That date could not be parsed.", False, False, self.name, "astrology")
        sun = rashi_from_longitude(self._data(birth)["positions"]["Sun"])
        lines = [f"Sun sign for that date: {sun['sanskrit']} ({sun['telugu']})."]
        if time_match:
            birth_with_time = birth.replace(hour=int(time_match.group(1)), minute=int(time_match.group(2)))
            moon = rashi_from_longitude(self._data(birth_with_time)["positions"]["Moon"])
            lines.append(
                f"Moon sign (using the time you gave): {moon['sanskrit']} ({moon['telugu']})."
            )
        else:
            lines.append("Moon sign needs the birth time; share it and I can add it.")
        return DelegatedResponse("\n".join(lines), True, False, self.name, "astrology")

    def _numerology_response(self, text: str) -> DelegatedResponse:
        match = re.search(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", text)
        if not match:
            return DelegatedResponse(
                "Numerology's most common starting point is Life Path Number, "
                "derived from the birth date. Share your date (YYYY-MM-DD) and I'll compute it.",
                True,
                False,
                self.name,
                "astrology",
            )
        try:
            number = life_path_number(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return DelegatedResponse("That date could not be parsed.", False, False, self.name, "astrology")
        return DelegatedResponse(
            f"Life Path Number: {number} — {NUMBER_MEANINGS[number]}. "
            "Numerology readings are interpretive, not predictive.",
            True,
            False,
            self.name,
            "astrology",
        )

    def _vaastu_response(self) -> DelegatedResponse:
        lines = ["Common vaastu associations (schools differ):"]
        for entry in VAASTU_DIRECTIONS:
            lines.append(
                f"• {entry['direction']} ({entry['telugu']}): {entry['element']} — {entry['common']}"
            )
        lines.append("Tell me your layout — entrance direction, kitchen, bedrooms — and I can suggest a checklist.")
        return DelegatedResponse("\n".join(lines), True, False, self.name, "astrology")

    def _knowledge_response(self, lowered: str) -> DelegatedResponse:
        if "rashi" in lowered or "రాశి" in lowered:
            return DelegatedResponse(
                "A rashi is one of the 12 zodiac signs, each spanning 30° of the ecliptic "
                "starting from Mesha (Aries). Ask for a birth date to compute yours.",
                True,
                False,
                self.name,
                "astrology",
            )
        if "nakshatra" in lowered or "నక్షత్ర" in lowered:
            return DelegatedResponse(
                "Nakshatras are the 27 lunar mansions, each spanning 13°20'. The Moon's "
                "current nakshatra is reported with live positions.",
                True,
                False,
                self.name,
                "astrology",
            )
        if "navagraha" in lowered or "గ్రహ" in lowered:
            names = ", ".join(f"{entry['sanskrit']} ({entry['telugu']})" for entry in NAVAGRAHAS)
            return DelegatedResponse(
                f"The nine grahas are: {names}. Ask for their current positions to see "
                "where they stand today.",
                True,
                False,
                self.name,
                "astrology",
            )
        return DelegatedResponse(
            "I can help with planetary positions, rashi/nakshatra, numerology, "
            "or vaastu. Ask, for example: 'where are the navagrahas today?'",
            True,
            False,
            self.name,
            "astrology",
        )
