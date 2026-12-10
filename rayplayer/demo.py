"""--demo: a built-in synth loop and a fake player, for screenshots and trying Ray out.

Nothing real is captured or controlled in demo mode.
"""
from __future__ import annotations

import time

import numpy as np

from .audio import CHUNK, SAMPLE_RATE, ThreadedCapture
from .players import MediaWatcher, Player
from .volume import VolumeControl


def synth_loop(seconds: float = 8.0, sr: int = SAMPLE_RATE, bpm: float = 118.0) -> np.ndarray:
    """Am-F-G-E arpeggios with bass, kick, snare and hi-hats. YAMNet hears it as music."""
    t = np.arange(int(sr * seconds)) / sr
    out = np.zeros_like(t)
    rng = np.random.default_rng(7)
    chords = [[220.0, 261.6, 329.6], [174.6, 220.0, 261.6], [196.0, 246.9, 293.7], [164.8, 207.7, 246.9]]
    step = 60.0 / bpm / 2                                   # eighth notes
    for k in range(int(seconds / step)):
        i0, i1 = int(k * step * sr), min(len(t), int((k + 1) * step * sr))
        tt = t[i0:i1] - k * step
        chord = chords[(k // 8) % 4]
        f = chord[k % 3] * (2 if (k // 3) % 2 else 1)
        tone = sum(a * np.sin(2 * np.pi * f * h * tt)
                   for h, a in ((1, 1.0), (2, 0.5), (3, 0.3), (4, 0.2), (6, 0.1), (8, 0.06)))
        out[i0:i1] += 0.35 * np.exp(-4 * tt) * tone
        if k % 2 == 0:
            out[i0:i1] += 0.4 * np.exp(-2 * tt) * np.sin(2 * np.pi * chord[0] / 2 * tt)          # bass
            out[i0:i1] += 0.9 * np.exp(-30 * tt) * np.sin(2 * np.pi * (50 + 60 * np.exp(-40 * tt)) * tt)  # kick
        if k % 4 == 2:
            out[i0:i1] += 0.35 * np.exp(-18 * tt) * rng.standard_normal(len(tt))                  # snare
        hat = np.diff(rng.standard_normal(len(tt) + 1))                                           # bright noise
        half = len(tt) // 2
        out[i0:i1] += 0.12 * np.exp(-70 * tt) * hat                                              # hi-hats on 16ths
        out[i0 + half:i1] += 0.08 * np.exp(-70 * tt[:i1 - i0 - half]) * hat[:i1 - i0 - half]
    return (0.3 * out / np.abs(out).max()).astype(np.float32)


class DemoCapture(ThreadedCapture):
    name = "Demo (built-in synth loop)"

    def __init__(self):
        super().__init__()
        self.playing = True
        self._audio = synth_loop()

    def capture_until_stopped(self):
        pos, t_next = 0, time.monotonic()
        while not self._stop.is_set():
            if self.playing:
                chunk = self._audio[pos:pos + CHUNK]
                pos = (pos + CHUNK) % (len(self._audio) - CHUNK)
                self.push(chunk)
            t_next += CHUNK / SAMPLE_RATE
            time.sleep(max(0.0, t_next - time.monotonic()))


class DemoPlayers(MediaWatcher):
    backend = "Demo player"
    TRACKS = [("Demo Track", "Ray Music Player"), ("Second Demo", "Ray Music Player"),
              ("Third Demo", "Ray Music Player")]

    def __init__(self, capture: DemoCapture):
        super().__init__(interval=0.5)
        self.cap = capture
        self.i = 0
        self.loop = "None"

    def poll(self):
        title, artist = self.TRACKS[self.i]
        status = "Playing" if self.cap.playing else "Paused"
        return [Player("ray-demo", "ray-demo", status, artist, title, "Demo", self.loop, "")]

    def do_command(self, player, action):
        if action == "play-pause":
            self.cap.playing = not self.cap.playing
        elif action == "next":
            self.i = (self.i + 1) % len(self.TRACKS)
        elif action == "previous":
            self.i = (self.i - 1) % len(self.TRACKS)

    def do_set_loop(self, player, mode):
        self.loop = mode


class DemoVolume(VolumeControl):
    """Pretend volume: the demo never touches the real output device."""
    backend = "Demo volume"

    def setup(self):
        self._v, self._m = 0.6, False

    def read(self):
        return self._v, self._m

    def write_level(self, v):
        self._v = v

    def write_mute(self, on):
        self._m = on


def make_demo_backend():
    cap = DemoCapture()
    return cap, None, DemoPlayers(cap)
