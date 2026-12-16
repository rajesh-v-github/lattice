"""Action backends, grouped by platform."""

from . import windows
from .windows import ActionResult

__all__ = ["windows", "ActionResult"]
