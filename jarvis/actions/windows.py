"""Windows action implementations.

Every function returns an ActionResult instead of raising, so the agent can
report a missing dependency or an unsupported capability in plain language.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass

from ..apps import resolve_app
from ..system import read_state


@dataclass
class ActionResult:
    ok: bool
    message: str
    data: dict | None = None


def _require_windows() -> ActionResult | None:
    if sys.platform.startswith("win"):
        return None
    return ActionResult(False, "This action is only implemented on Windows in this build.")


# ---------------------------------------------------------------- volume ---


def _endpoint_volume():
    from comtypes import CLSCTX_ALL
    from comtypes.gen import AudioEndpointVolume
    from pycaw.pycaw import AudioUtilities

    devices = AudioUtilities.GetSpeakers()
    return devices.Activate(AudioEndpointVolume, CLSCTX_ALL, None)


def get_volume() -> ActionResult:
    guard = _require_windows()
    if guard:
        return guard
    try:
        value, muted = _endpoint_volume().GetMasterVolume()
        level = round(float(value) * 100)
        return ActionResult(
            True,
            f"Volume at {level}%.",
            data={"level": level, "muted": bool(muted)},
        )
    except Exception as exc:
        return ActionResult(False, f"Volume control unavailable: {exc}")


def set_volume(level: int) -> ActionResult:
    guard = _require_windows()
    if guard:
        return guard
    level = max(0, min(100, int(level)))
    try:
        _endpoint_volume().SetMasterVolume(level / 100.0, None)
        return ActionResult(True, f"Volume set to {level}%.", data={"level": level})
    except Exception as exc:
        return ActionResult(False, f"Volume control unavailable: {exc}")


def adjust_volume(delta: int) -> ActionResult:
    guard = _require_windows()
    if guard:
        return guard
    try:
        current = int(round(float(_endpoint_volume().GetMasterVolume()[0]) * 100))
    except Exception as exc:
        return ActionResult(False, f"Volume control unavailable: {exc}")
    return set_volume(current + delta)


def mute() -> ActionResult:
    guard = _require_windows()
    if guard:
        return guard
    try:
        _endpoint_volume().SetMute(True, None)
        return ActionResult(True, "Muted.")
    except Exception as exc:
        return ActionResult(False, f"Could not mute: {exc}")


def unmute() -> ActionResult:
    guard = _require_windows()
    if guard:
        return guard
    try:
        _endpoint_volume().SetMute(False, None)
        return ActionResult(True, "Sound on.")
    except Exception as exc:
        return ActionResult(False, f"Could not unmute: {exc}")


# ---------------------------------------------------------------- media ----


_MEDIA_KEYS = {
    "media_play": 0xB3,
    "media_pause": 0xB3,
    "media_next": 0xB0,
    "media_previous": 0xB1,
    "media_stop": 0xB2,
}

_MEDIA_LABELS = {
    "media_next": "Skipped to the next track.",
    "media_previous": "Previous track.",
    "media_stop": "Stopped playback.",
}


def _tap_key(vk: int) -> None:
    user32 = ctypes.windll.user32
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, 2, 0)  # KEYEVENTF_KEYUP


def media_key(action: str) -> ActionResult:
    guard = _require_windows()
    if guard:
        return guard
    vk = _MEDIA_KEYS.get(action)
    if vk is None:
        return ActionResult(False, f"Unknown media action: {action}")
    try:
        _tap_key(vk)
        label = _MEDIA_LABELS.get(action, "Toggled play/pause.")
        return ActionResult(True, label)
    except Exception as exc:
        return ActionResult(False, f"Media key failed: {exc}")


# ---------------------------------------------------------------- launch ----


def launch_app(app: str) -> ActionResult:
    guard = _require_windows()
    if guard:
        return guard
    commands = resolve_app(app)
    if not commands:
        return ActionResult(False, f"No known application matches '{app}'.")
    target = commands[0]
    try:
        if target.lower().endswith(".exe"):
            exe = shutil.which(target)
            if exe is None:
                return ActionResult(False, f"{target} was not found on PATH.")
            subprocess.Popen([exe], shell=False)
        else:
            os.startfile(target)  # type: ignore[attr-defined]
        return ActionResult(True, f"Opening {app}.")
    except Exception as exc:
        return ActionResult(False, f"Could not open {app}: {exc}")


# ----------------------------------------------------------------- lock ----


def lock_screen() -> ActionResult:
    guard = _require_windows()
    if guard:
        return guard
    try:
        ctypes.windll.user32.LockWorkStation()
        return ActionResult(True, "Screen locked.")
    except Exception as exc:
        return ActionResult(False, f"Could not lock the screen: {exc}")


# ---------------------------------------------------------------- queries --


def battery() -> ActionResult:
    state = read_state()
    if state.battery_percent is None:
        return ActionResult(False, "No battery readings available on this machine.")
    mode = "charging" if state.battery_charging else "on battery"
    return ActionResult(
        True,
        f"Battery at {state.battery_percent:.0f}% ({mode}).",
        data={"percent": state.battery_percent, "charging": state.battery_charging},
    )


def disk() -> ActionResult:
    state = read_state()
    if state.disk_free_percent is None:
        return ActionResult(False, "Could not read disk usage.")
    return ActionResult(
        True,
        f"Disk {state.disk_path}: {state.disk_free_percent:.0f}% free.",
        data={"free_percent": state.disk_free_percent, "path": state.disk_path},
    )


def memory() -> ActionResult:
    state = read_state()
    if state.memory_percent is None:
        return ActionResult(False, "Could not read memory usage.")
    return ActionResult(
        True,
        f"Memory: {state.memory_percent:.0f}% in use.",
        data={"percent": state.memory_percent},
    )


def cpu() -> ActionResult:
    state = read_state()
    if state.cpu_percent is None:
        return ActionResult(False, "Could not read CPU load.")
    return ActionResult(
        True,
        f"CPU load: {state.cpu_percent:.0f}%.",
        data={"percent": state.cpu_percent},
    )


def system_summary() -> ActionResult:
    state = read_state()
    parts: list[str] = []
    if state.cpu_percent is not None:
        parts.append(f"CPU load {state.cpu_percent:.0f}%")
    if state.memory_percent is not None:
        parts.append(f"{state.memory_percent:.0f}% of memory in use")
    if state.disk_free_percent is not None:
        parts.append(f"{state.disk_free_percent:.0f}% free on {state.disk_path}")
    if state.battery_percent is not None:
        mode = "charging" if state.battery_charging else "on battery"
        parts.append(f"battery {state.battery_percent:.0f}% ({mode})")
    if not parts:
        return ActionResult(False, "System readings are unavailable right now.")
    return ActionResult(True, "System check: " + ", ".join(parts) + ".")
