"""Audio capture base: a 2 s ring of 16 kHz mono float32 plus a 20 ms peak history.

Platform backends (platform_linux / _windows / _macos) subclass AudioCapture and
feed it with push() from their own background thread.
"""
from __future__ import annotations

import threading
import time
from collections import deque

import numpy as np

SAMPLE_RATE = 16000
CHUNK = 320                         # 20 ms at 16 kHz


class AudioCapture:
    """Base class. Does nothing on its own (used when no backend is available)."""

    name = "No audio backend"
    gated = False                   # True: Engine runs it only while an app is playing

    def __init__(self):
        self._lock = threading.Lock()
        self._chunks: deque[np.ndarray] = deque(maxlen=100)     # 2 s
        self._peaks: deque[float] = deque(maxlen=600)           # 12 s
        self._pending = np.zeros(0, np.float32)
        self.n_chunks = 0
        self.last_data = 0.0
        self.status = ""            # human readable problem, "" when all is well

    # -- lifecycle (overridden by backends)
    @property
    def running(self) -> bool:
        return False

    def start(self):
        pass

    def stop(self):
        pass

    # -- producer side
    def push(self, x):
        x = np.asarray(x, dtype=np.float32).reshape(-1)
        if self._pending.size:
            x = np.concatenate([self._pending, x])
        n = len(x) // CHUNK
        with self._lock:
            for i in range(n):
                c = x[i * CHUNK:(i + 1) * CHUNK]
                self._chunks.append(c)
                self._peaks.append(float(np.abs(c).max()))
                self.n_chunks += 1
            if n:
                self.last_data = time.monotonic()
                self.status = ""
        self._pending = x[n * CHUNK:].copy()

    # -- consumer side
    def latest(self, n: int) -> np.ndarray:
        with self._lock:
            chunks = list(self._chunks)
        if not chunks:
            return np.zeros(n, np.float32)
        x = np.concatenate(chunks)
        if len(x) < n:
            x = np.pad(x, (n - len(x), 0))
        return x[-n:]

    def peaks_since(self, count: int) -> tuple[list[float], int]:
        with self._lock:
            new = min(self.n_chunks - count, len(self._peaks))
            peaks = list(self._peaks)[-new:] if new > 0 else []
            return peaks, self.n_chunks

    def fresh(self, max_age: float = 0.5) -> bool:
        return time.monotonic() - self.last_data < max_age


class ThreadedCapture(AudioCapture):
    """Helper for backends that read blocks in a loop (Windows, macOS)."""

    def __init__(self):
        super().__init__()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="ray-capture")
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.capture_until_stopped()
            except Exception as e:          # device vanished, driver error, missing package...
                self.status = f"{type(e).__name__}: {e}"
            self._stop.wait(2.0)

    def capture_until_stopped(self):
        raise NotImplementedError
