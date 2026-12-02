#!/usr/bin/env python3
"""Sanity tests for the numpy YAMNet port: known sounds must get the right labels.

  python3 tests/test_yamnet.py      (needs scipy; the speech test needs espeak or espeak-ng)
"""
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rayplayer.yamnet import YAMNet, SAMPLE_RATE  # noqa: E402

SR = SAMPLE_RATE


def speech(text="Hello, this is a short test of the speech detector. It should hear a person talking."):
    tts = shutil.which("espeak-ng") or shutil.which("espeak")
    if not tts:
        return None
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "s.wav"
        subprocess.run([tts, "-s", "150", "-w", str(p), text], check=True, capture_output=True)
        with wave.open(str(p)) as w:
            sr, n = w.getframerate(), w.getnframes()
            x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    from math import gcd
    g = gcd(SR, sr)
    return resample_poly(x, SR // g, sr // g).astype(np.float32)


def tune(seconds=2.0):
    """A little synth tune: chord tones with harmonics + kick drum."""
    t = np.arange(int(SR * seconds)) / SR
    out = np.zeros_like(t)
    notes = [261.6, 329.6, 392.0, 523.3, 392.0, 329.6, 293.7, 349.2]
    step = seconds / len(notes)
    for i, f in enumerate(notes):
        m = (t >= i * step) & (t < (i + 1) * step)
        tt = t[m] - i * step
        env = np.exp(-3 * tt)
        for h, a in [(1, 1.0), (2, 0.5), (3, 0.3), (4, 0.15)]:
            out[m] += a * env * np.sin(2 * np.pi * f * h * tt)
        out[m] += 0.6 * np.sin(2 * np.pi * (f / 2) * tt) * env      # bass
        kick = np.exp(-25 * tt) * np.sin(2 * np.pi * 60 * tt)
        out[m] += 0.9 * kick
    return (0.25 * out / np.abs(out).max()).astype(np.float32)


def run():
    m = YAMNet(ROOT / "model")
    cases = {
        "silence": (np.zeros(SR, np.float32), "Silence"),
        "sine 440 Hz": ((0.3 * np.sin(2 * np.pi * 440 * np.arange(SR) / SR)).astype(np.float32), {"Sine wave", "Dial tone", "Telephone", "Busy signal", "Beep, bleep"}),  # 440 Hz is part of a real dial tone
        "espeak speech": (speech(), "Speech"),
        "synth tune": (tune(), "Music"),
    }
    ok = True
    for name, (x, want) in cases.items():
        if x is None:
            print(f"[SKIP] {name:14s} (install espeak-ng or espeak)")
            continue
        # score each 0.975 s window (hop 0.48 s) and average, like YAMNet's clip mode
        starts = range(0, max(1, len(x) - 15600 + 1), 7680)
        t0 = time.perf_counter()
        s = np.mean([m.classify(x[i:i + 15600]) for i in starts], axis=0)
        ms = (time.perf_counter() - t0) * 1000 / len(starts)
        top = m.top(s, 5)
        wants = want if isinstance(want, set) else {want}
        hit = bool(wants & {n for n, _ in top[:3]})
        ok &= hit
        print(f"[{'PASS' if hit else 'FAIL'}] {name:14s} want {'/'.join(sorted(wants))[:12]!r:14s} ({ms:5.1f} ms/patch) top: "
              + ", ".join(f"{n} {p:.2f}" for n, p in top))
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
