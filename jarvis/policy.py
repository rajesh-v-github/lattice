"""Action safety tiers.

READ_ONLY actions never change state. SAFE actions are reversible and execute
immediately. GUARDED actions must be confirmed by the user before they run.
The tiers are data, not if-statements scattered through the code, so adding a
destructive action later means adding it here first.
"""

from __future__ import annotations

READ_ONLY = frozenset(
    {
        "system_summary",
        "battery",
        "disk",
        "memory",
        "cpu",
        "help",
    }
)

GUARDED: frozenset[str] = frozenset()  # e.g. {"quit_app", "delete_file"} later


def is_guarded(action: str) -> bool:
    return action in GUARDED
