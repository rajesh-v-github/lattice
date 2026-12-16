"""Alias table for "open <app>" style commands."""

from __future__ import annotations

# alias -> executable or shell target (first entry is used)
APP_ALIASES: dict[str, list[str]] = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "file explorer": ["explorer.exe"],
    "explorer": ["explorer.exe"],
    "this pc": ["explorer.exe"],
    "chrome": ["chrome.exe"],
    "google chrome": ["chrome.exe"],
    "firefox": ["firefox.exe"],
    "edge": ["msedge.exe"],
    "microsoft edge": ["msedge.exe"],
    "vscode": ["code.exe"],
    "visual studio code": ["code.exe"],
    "code": ["code.exe"],
    "terminal": ["wt.exe"],
    "command prompt": ["cmd.exe"],
    "cmd": ["cmd.exe"],
    "powershell": ["powershell.exe"],
    "spotify": ["spotify.exe"],
    "settings": ["ms-settings:"],
    "settings app": ["ms-settings:"],
}


def resolve_app(text: str) -> list[str] | None:
    """Return executable candidates for the longest matching alias."""
    lowered = text.lower()
    for alias in sorted(APP_ALIASES, key=len, reverse=True):
        if alias in lowered:
            return APP_ALIASES[alias]
    return None
