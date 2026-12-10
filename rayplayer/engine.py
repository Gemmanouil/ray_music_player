"""Picks the right backend for this OS and ties capture, players and detector together."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from .audio import AudioCapture
from .detector import Detector
from .players import MediaWatcher, Player
from .volume import VolumeControl, make_volume


def make_backend():
    """-> (audio capture, app watcher or None, media watcher)"""
    if sys.platform.startswith("linux"):
        from .platform_linux import MonitorCapture, PlayerctlWatcher, SinkWatcher
        return MonitorCapture(), SinkWatcher(), PlayerctlWatcher()
    if sys.platform == "win32":
        from .platform_windows import LoopbackCapture, WinMediaWatcher
        return LoopbackCapture(), None, WinMediaWatcher()
    if sys.platform == "darwin":
        from .platform_macos import AppleScriptWatcher, DeviceCapture
        return DeviceCapture(), None, AppleScriptWatcher()
    return AudioCapture(), None, MediaWatcher()


class Engine:
    def __init__(self, model_dir: Path, backend=None, volume: VolumeControl | None = None):
        self.capture, self.apps, self.players = backend or make_backend()
        self.volume = volume or make_volume()
        self.detector = Detector(self.capture, model_dir)
        self._last_active = 0.0

    def start(self):
        if self.apps is not None:
            self.apps.start()
        self.players.start()
        self.volume.start()
        self.detector.start()
        self.tick()

    def tick(self):
        """Linux: capture only while some app is actually playing. Elsewhere: always."""
        gate = self.capture.gated and self.apps is not None and getattr(self.apps, "available", True)
        if not gate:
            self.capture.start()
            return
        now = time.monotonic()
        if self.apps.apps:
            self._last_active = now
            self.capture.start()
        elif self.capture.running and now - self._last_active > 4.0:
            self.capture.stop()

    def active_apps(self) -> list[dict]:
        return self.apps.apps if self.apps is not None else []

    def current_player(self) -> Player | None:
        return self.players.current(self.active_apps())

    def source_name(self) -> str:
        p = self.current_player()
        apps = self.active_apps()
        if p and p.status == "Playing":
            return p.pretty
        if apps:
            return apps[0]["name"]
        return p.pretty if p else ""

    def status_lines(self) -> list[str]:
        lines = [f"Audio: {self.capture.name}" + (f" - {self.capture.status}" if self.capture.status else "")]
        lines.append(f"Players: {self.players.backend}" + (f" - {self.players.status}" if self.players.status else ""))
        v = self.volume
        lines.append(f"Volume: {v.backend}" + (f" - {v.status}" if v.status else ""))
        return lines

    def stop(self):
        self.capture.stop()
