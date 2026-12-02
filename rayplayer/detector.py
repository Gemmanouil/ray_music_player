"""Music / talk / silence detection: YAMNet twice a second, smoothed, with hysteresis."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .audio import AudioCapture
from .yamnet import PATCH_SAMPLES, YAMNet

SILENCE_RMS = 10 ** (-58 / 20)          # quieter than about -58 dBFS = silence

# AudioSet class indices (see model/yamnet_class_map.csv)
MUSIC_IDX = np.r_[132:277, 24:33]       # "Music".."Scary music" + Singing, Choir, Rapping, Humming...
TALK_IDX = np.r_[0:6]                   # Speech, Child speech, Conversation, Narration, Babbling, Speech synth
GENRE_IDX = np.r_[134:277]              # instruments and genres (more specific than "Music")
IGNORE_FOR_SOUND = {494, 500, 501, 502, 503, 504, 505, 506}   # Silence and room/reverb tags


@dataclass
class Detection:
    label: str = "QUIET"     # QUIET | MUSIC | TALK | MIXED | SOUND
    music: float = 0.0
    talk: float = 0.0
    detail: str = ""         # e.g. "Hip hop music" or, for SOUND, the top sound class
    top: list = field(default_factory=list)


class Detector(threading.Thread):
    STEP = 0.48              # seconds between checks (YAMNet's own patch hop)

    def __init__(self, capture: AudioCapture, model_dir: Path):
        super().__init__(daemon=True, name="ray-detector")
        self.capture = capture
        self.model = YAMNet(model_dir)
        self._lock = threading.Lock()
        self._state = Detection()
        self._ema: np.ndarray | None = None
        self._pending = ("QUIET", 0)
        self._quiet_since: float | None = time.monotonic()

    @property
    def state(self) -> Detection:
        with self._lock:
            return self._state

    def run(self):
        while True:
            t0 = time.monotonic()
            try:
                self.step()
            except Exception:
                pass                     # never let the detector die
            time.sleep(max(0.05, self.STEP - (time.monotonic() - t0)))

    def step(self):
        now = time.monotonic()
        x = self.capture.latest(PATCH_SAMPLES)
        rms = float(np.sqrt(np.mean(x[-8000:] ** 2)))
        if not self.capture.fresh(0.6) or rms < SILENCE_RMS:
            if self._quiet_since is None:
                self._quiet_since = now
            if now - self._quiet_since > 1.2:
                self._ema = None
                self._publish(Detection("QUIET"), force=True)
            return
        self._quiet_since = None
        scores = self.model.classify(x)
        self._ema = scores if self._ema is None else 0.65 * self._ema + 0.35 * scores   # ~1.5 s memory
        s = self._ema
        music = float(s[MUSIC_IDX].max())
        talk = float(s[TALK_IDX].max())
        if music >= 0.30 and talk >= 0.40:
            label = "MIXED"
        elif music >= 0.22 and music >= 0.7 * talk:
            label = "MUSIC"
        elif talk >= 0.25:
            label = "TALK"
        else:
            label = "SOUND"
        detail = ""
        g = GENRE_IDX[int(np.argmax(s[GENRE_IDX]))]
        if label in ("MUSIC", "MIXED") and s[g] >= 0.12:
            detail = self.model.class_names[g]
        elif label == "SOUND":
            order = [i for i in np.argsort(s)[::-1][:6] if i not in IGNORE_FOR_SOUND]
            detail = self.model.class_names[order[0]] if order else ""
        self._publish(Detection(label, music, talk, detail, self.model.top(s, 5)))

    def _publish(self, d: Detection, force: bool = False):
        with self._lock:
            cur = self._state
        if not force and cur.label != "QUIET" and d.label != cur.label:
            # hysteresis: a new label has to win 2x in a row (~1 s); "SOUND" 3x (~1.5 s),
            # so spoken word over a music bed doesn't flicker to SOUND in a quiet moment
            lab, n = self._pending
            n = n + 1 if lab == d.label else 1
            self._pending = (d.label, n)
            if n < (3 if d.label == "SOUND" else 2):
                d = Detection(cur.label, d.music, d.talk, cur.detail, d.top)
        else:
            self._pending = (d.label, 0)
        with self._lock:
            self._state = d
