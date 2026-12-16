"""Platform-neutral system readings, with graceful fallbacks."""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass


@dataclass
class SystemState:
    cpu_percent: float | None = None
    memory_percent: float | None = None
    disk_free_percent: float | None = None
    disk_path: str | None = None
    battery_percent: float | None = None
    battery_charging: bool | None = None
    error: str | None = None


def _disk_path() -> str:
    return "C:\\" if sys.platform.startswith("win") else "/"


def read_state() -> SystemState:
    state = SystemState()
    try:
        import psutil  # optional dependency
    except ImportError:
        state.error = "psutil not installed; install it for richer readings"
        state.disk_free_percent = round(shutil.disk_usage(_disk_path()).free / shutil.disk_usage(_disk_path()).total * 100, 1)
        state.disk_path = _disk_path()
        return state

    try:
        # interval=None returns 0.0 on the first call; a short sample gives a
        # meaningful value for a one-shot query.
        state.cpu_percent = round(psutil.cpu_percent(interval=0.1), 1)
    except Exception:
        pass
    try:
        vm = psutil.virtual_memory()
        state.memory_percent = round(vm.percent, 1)
    except Exception:
        pass
    try:
        usage = psutil.disk_usage(_disk_path())
        state.disk_free_percent = round(usage.free / usage.total * 100, 1)
        state.disk_path = _disk_path()
    except Exception:
        pass
    try:
        battery = psutil.sensors_battery()
        if battery is not None:
            state.battery_percent = round(battery.percent, 1)
            state.battery_charging = bool(battery.power_plugged)
    except Exception:
        pass
    return state
