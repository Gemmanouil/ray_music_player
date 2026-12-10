"""System (output device) volume: read it, set it, mute it.

Linux: pactl on the default sink (PipeWire or PulseAudio).
Windows (experimental): pycaw on the default speakers.
macOS (experimental): AppleScript "output volume".

All calls run on a background thread so the UI never waits on a subprocess. Setting the
volume many times quickly (a drag, the mouse wheel) only sends the last value.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import threading


class VolumeControl(threading.Thread):
    backend = "none"

    def __init__(self, interval: float = 1.5):
        super().__init__(daemon=True, name="ray-volume")
        self.interval = interval
        self.level: float | None = None     # 0.0 .. 1.0 (Linux can go above 1.0); None = unknown
        self.muted = False
        self.status = ""
        self.watching = True                # poll only while Ray is on screen
        self._want_level: float | None = None
        self._want_mute: bool | None = None
        self._wake = threading.Event()
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return self.level is not None

    # -- public API (UI thread)
    def set_level(self, v: float):
        v = max(0.0, min(1.0, v))
        with self._lock:
            self._want_level = v
        self.level = v                      # instant feedback; the poll corrects it if it failed
        if self.muted and v > 0:
            self.set_muted(False)
        self._wake.set()

    def set_muted(self, on: bool):
        with self._lock:
            self._want_mute = bool(on)
        self.muted = bool(on)
        self._wake.set()

    def refresh(self):
        self._wake.set()

    # -- thread
    def run(self):
        self.setup()
        while True:
            with self._lock:
                lv, mu = self._want_level, self._want_mute
                self._want_level = self._want_mute = None
            try:
                if lv is not None:
                    self.write_level(lv)
                if mu is not None:
                    self.write_mute(mu)
                if self.watching or self.level is None:
                    got = self.read()
                    with self._lock:
                        pending = self._want_level is not None or self._want_mute is not None
                    if got is not None and not pending:
                        self.level, self.muted = got
                    self.status = ""
            except Exception as e:
                self.status = f"{type(e).__name__}: {e}"
            self._wake.wait(self.interval)
            self._wake.clear()

    # -- backend hooks
    def setup(self):
        pass

    def read(self) -> tuple[float, bool] | None:
        return None

    def write_level(self, v: float):
        pass

    def write_mute(self, on: bool):
        pass


class PactlVolume(VolumeControl):
    backend = "pactl (default output)"

    def setup(self):
        if not shutil.which("pactl"):
            self.status = "Install pulseaudio-utils (pactl) for volume control"

    def _run(self, *args) -> str:
        return subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=3).stdout

    def read(self):
        if not shutil.which("pactl"):
            return None
        m = re.search(r"(\d+)%", self._run("get-sink-volume", "@DEFAULT_SINK@"))
        if not m:
            return None
        muted = "yes" in self._run("get-sink-mute", "@DEFAULT_SINK@").lower()
        return int(m.group(1)) / 100.0, muted

    def write_level(self, v):
        self._run("set-sink-volume", "@DEFAULT_SINK@", f"{round(v * 100)}%")

    def write_mute(self, on):
        self._run("set-sink-mute", "@DEFAULT_SINK@", "1" if on else "0")


class WinVolume(VolumeControl):
    backend = "Windows (pycaw)"

    def setup(self):
        try:
            import comtypes
            comtypes.CoInitialize()
        except Exception:
            pass
        self._ep = None

    def _endpoint(self):
        if self._ep is None:
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            dev = AudioUtilities.GetSpeakers()
            ep = getattr(dev, "EndpointVolume", None)          # pycaw >= 20240210
            if ep is None:
                from ctypes import POINTER, cast
                from comtypes import CLSCTX_ALL
                ep = cast(dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None),
                          POINTER(IAudioEndpointVolume))
            self._ep = ep
        return self._ep

    def read(self):
        try:
            ep = self._endpoint()
        except ImportError:
            self.status = "pip install pycaw"
            return None
        return float(ep.GetMasterVolumeLevelScalar()), bool(ep.GetMute())

    def write_level(self, v):
        self._endpoint().SetMasterVolumeLevelScalar(float(v), None)

    def write_mute(self, on):
        self._endpoint().SetMute(int(on), None)


class MacVolume(VolumeControl):
    backend = "macOS (AppleScript)"

    def _osa(self, script: str) -> str:
        return subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=3).stdout

    def read(self):
        out = self._osa("set s to get volume settings\n"
                        "return (output volume of s as text) & \",\" & (output muted of s as text)")
        vol, _, mut = out.strip().partition(",")
        if not vol.isdigit():                 # "missing value": the output device has no volume
            return None
        return int(vol) / 100.0, mut.strip() == "true"

    def write_level(self, v):
        self._osa(f"set volume output volume {round(v * 100)}")

    def write_mute(self, on):
        self._osa(f"set volume output muted {'true' if on else 'false'}")


def make_volume() -> VolumeControl:
    if sys.platform.startswith("linux"):
        return PactlVolume()
    if sys.platform == "win32":
        return WinVolume()
    if sys.platform == "darwin":
        return MacVolume()
    return VolumeControl()
