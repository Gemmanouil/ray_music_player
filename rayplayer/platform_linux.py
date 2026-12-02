"""Linux backend: PipeWire/PulseAudio monitor capture, pactl app list, MPRIS via playerctl."""
from __future__ import annotations

import ctypes
import json
import shutil
import signal
import subprocess
import threading

from .audio import CHUNK, SAMPLE_RATE, AudioCapture
from .players import MediaWatcher, Player

try:
    _libc = ctypes.CDLL("libc.so.6", use_errno=True)
except OSError:
    _libc = None


def _die_with_parent():
    """The recorder gets SIGTERM if Ray dies, so it never lingers."""
    if _libc is not None:
        _libc.prctl(1, signal.SIGTERM)          # PR_SET_PDEATHSIG


class MonitorCapture(AudioCapture):
    """Records what the default output device plays (its monitor).

    PipeWire: pw-record with stream.capture.sink + node.passive, so it follows the
    default output and never keeps the sound card / Bluetooth headset awake.
    Fallback: parec on @DEFAULT_MONITOR@ (plain PulseAudio systems).
    """

    gated = True

    def __init__(self):
        super().__init__()
        self._proc: subprocess.Popen | None = None
        if shutil.which("pw-record"):
            self.name = "PipeWire (output monitor)"
        elif shutil.which("parec"):
            self.name = "PulseAudio (output monitor)"
        else:
            self.name = "none"
            self.status = "Install PipeWire (pw-record) or pulseaudio-utils (parec)"

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _cmd(self):
        if shutil.which("pw-record"):
            props = ('{ stream.capture.sink=true node.passive=true node.name=ray-music-player '
                     'media.name="Ray visualizer" application.name="Ray" '
                     'application.icon-name=ray-music-player }')
            return ["pw-record", "--container", "raw", "--format", "f32", "--rate", str(SAMPLE_RATE),
                    "--channels", "1", "--latency", "20ms", "-P", props, "-"]
        if shutil.which("parec"):
            return ["parec", "--device=@DEFAULT_MONITOR@", "--format=float32le", f"--rate={SAMPLE_RATE}",
                    "--channels=1", "--latency-msec=20", "--client-name=Ray",
                    "--stream-name=Ray visualizer"]
        return None

    def start(self):
        if self.running:
            return
        cmd = self._cmd()
        if not cmd:
            return
        try:
            self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                          stdin=subprocess.DEVNULL, bufsize=0,
                                          preexec_fn=_die_with_parent)
        except OSError as e:
            self._proc, self.status = None, str(e)
            return
        threading.Thread(target=self._reader, args=(self._proc,), daemon=True,
                         name="ray-capture").start()

    def stop(self):
        p, self._proc = self._proc, None
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(1.0)
            except subprocess.TimeoutExpired:
                p.kill()

    def _reader(self, proc: subprocess.Popen):
        import numpy as np
        nbytes = CHUNK * 4
        buf = b""
        while True:
            data = proc.stdout.read(nbytes - len(buf))
            if not data:
                break
            buf += data
            if len(buf) == nbytes:
                self.push(np.frombuffer(buf, dtype="<f4"))
                buf = b""


class SinkWatcher(threading.Thread):
    """Which apps are sending sound to the speakers right now (uncorked sink inputs)."""

    def __init__(self, interval: float = 1.0):
        super().__init__(daemon=True, name="ray-sinks")
        self.interval = interval
        self.available = bool(shutil.which("pactl"))
        self._lock = threading.Lock()
        self._apps: list[dict] = []

    @property
    def apps(self) -> list[dict]:
        with self._lock:
            return list(self._apps)

    def run(self):
        if not self.available:
            return
        stop = threading.Event()
        while True:
            apps = []
            try:
                out = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"],
                                     capture_output=True, text=True, timeout=3)
                for s in json.loads(out.stdout or "[]"):
                    if s.get("corked"):
                        continue
                    pr = s.get("properties", {})
                    if pr.get("media.role") == "event":          # notification sounds
                        continue
                    apps.append({
                        "name": pr.get("application.name") or pr.get("application.process.binary") or "?",
                        "binary": pr.get("application.process.binary", ""),
                    })
            except (OSError, subprocess.SubprocessError, ValueError):
                pass
            with self._lock:
                self._apps = apps
            stop.wait(self.interval)


_SEP = "\x1f"
_FIELDS = ["playerName", "playerInstance", "status", "artist", "title", "album", "loop", "mpris:artUrl"]


class PlayerctlWatcher(MediaWatcher):
    """MPRIS players (Spotify, Firefox, Chromium, VLC, ...) through playerctl."""

    backend = "MPRIS (playerctl)"

    def setup(self):
        if not shutil.which("playerctl"):
            self.status = "Install playerctl for song titles and controls"

    def poll(self) -> list[Player]:
        if not shutil.which("playerctl"):
            return []
        fmt = _SEP.join("{{%s}}" % f for f in _FIELDS)
        out = subprocess.run(["playerctl", "-a", "metadata", "--format", fmt],
                             capture_output=True, text=True, timeout=3)
        players = []
        for line in out.stdout.splitlines():
            parts = line.split(_SEP)
            if len(parts) == len(_FIELDS):
                players.append(Player(*parts))
        return players

    def do_command(self, player: Player, action: str):
        subprocess.run(["playerctl", "-p", player.instance, action],
                       capture_output=True, timeout=3)

    def do_set_loop(self, player: Player, mode: str):
        subprocess.run(["playerctl", "-p", player.instance, "loop", mode],
                       capture_output=True, timeout=3)
