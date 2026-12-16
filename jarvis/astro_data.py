"""Astronomical positions via the optional ``ephem`` package.

Jarvis does not bundle planetary ephemerides. Install ``ephem`` to enable
live positions: ``pip install ephem`` (or ``pip install -r
requirements-astrology.txt``). Without it, the Jyotisha specialist still
answers knowledge questions but cannot compute current positions.

Geocentric ecliptic longitude is returned in degrees [0, 360), measured from
the vernal equinox — the convention astrology uses for signs and nakshatras.
"""

from __future__ import annotations

import datetime as dt
import math
import re


class AstroDataError(RuntimeError):
    """Raised when ephemeris data is unavailable or a lookup fails."""


def ephem_available() -> bool:
    """Whether the optional ephem package can be imported."""
    import importlib.util

    return importlib.util.find_spec("ephem") is not None


def _ephem_module():
    try:
        import ephem  # type: ignore
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise AstroDataError(
            "Planetary positions require the optional 'ephem' package. "
            "Install it with: pip install ephem"
        ) from exc
    return ephem


_OBLIQUITY_DEG = 23.4393
_ANGLE_RE = re.compile(r"^[+-]?\d+:\d{1,2}(:\d{1,2}(\.\d+)?)?$")


def _parse_angle(value) -> float:
    """Parse an ephem angle string ('18:45:58.77' or '-23:01:02.0') or float.

    ``ephem.Angle`` subclasses ``float`` (its value is radians) but renders as
    hours:minutes:seconds, so float-like values containing ':' take the
    string path; plain numbers stay degrees.
    """
    if isinstance(value, (int, float)) and ":" not in str(value):
        return float(value)
    text = str(value).strip()
    sign = 1.0
    if text.startswith("-"):
        sign = -1.0
        text = text[1:]
    elif text.startswith("+"):
        text = text[1:]
    parts = [float(part) for part in text.split(":")]
    if len(parts) == 1:
        value = parts[0]
    elif len(parts) == 2:
        value = parts[0] + parts[1] / 60
    else:
        value = parts[0] + parts[1] / 60 + parts[2] / 3600
    return sign * value


def _ecliptic_longitude(body) -> float:
    if hasattr(body, "longitude"):
        return float(body.longitude) % 360
    # Ephem reports RA in hours, Dec in degrees.
    ra_deg = _parse_angle(body.ra) * 15.0
    dec_deg = _parse_angle(body.dec)
    ra = math.radians(ra_deg)
    dec = math.radians(dec_deg)
    eps = math.radians(_OBLIQUITY_DEG)
    x = math.sin(ra) * math.cos(eps) + math.tan(dec) * math.sin(eps)
    y = math.cos(ra)
    return math.degrees(math.atan2(x, y)) % 360


def planet_positions(when: dt.datetime, module=None) -> dict:
    """Return positions, retrograde flags, elongation and tithi for ``when``.

    ``when`` should be a naive UTC datetime (``datetime.utcnow()``).
    """
    ephem = module or _ephem_module()
    bodies = {
        "Sun": ephem.Sun,
        "Moon": ephem.Moon,
        "Mercury": ephem.Mercury,
        "Venus": ephem.Venus,
        "Mars": ephem.Mars,
        "Jupiter": ephem.Jupiter,
        "Saturn": ephem.Saturn,
    }
    positions: dict[str, float] = {}
    for name, body_cls in bodies.items():
        try:
            body = body_cls()
            body.compute(when)
            longitude = _ecliptic_longitude(body)
        except Exception as exc:  # pragma: no cover - library-specific
            raise AstroDataError(f"Could not compute {name}: {exc}") from exc
        positions[name] = longitude % 360

    retrograde: dict[str, bool] = {}
    yesterday = when - dt.timedelta(days=1)
    for name, body_cls in bodies.items():
        body = body_cls()
        body.compute(yesterday)
        previous = _ecliptic_longitude(body)
        if positions[name] < previous - 0.05:
            retrograde[name] = True

    elongation = (positions["Moon"] - positions["Sun"]) % 360
    return {
        "positions": positions,
        "retrograde": retrograde,
        "elongation": elongation,
        "tithi": int(elongation // 12) + 1,
    }
