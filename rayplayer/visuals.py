"""Ray's three looks (mirrored bars, scrolling wave, oscilloscope) and the data behind them."""
from __future__ import annotations

import time
from collections import deque

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen

from .audio import SAMPLE_RATE, AudioCapture

N_BANDS = 48
TILT_DB_PER_OCTAVE = 4.5        # lift the treble so cymbals/vocals show (like most visualizers)

# (id, name) - the small button next to repeat steps through these
STYLES = [("bars", "Mirrored bars"), ("wave", "Scrolling wave"), ("scope", "Oscilloscope")]


def _band_bins(n_fft=1024, n_bands=N_BANDS, lo=40.0, hi=7600.0):
    freqs = np.fft.rfftfreq(n_fft, 1 / SAMPLE_RATE)
    edges = np.geomspace(lo, hi, n_bands + 1)
    bins = []
    for a, b in zip(edges[:-1], edges[1:]):
        idx = np.where((freqs >= a) & (freqs < b))[0]
        if idx.size == 0:
            idx = np.array([int(np.argmin(np.abs(freqs - (a + b) / 2)))])
        bins.append(idx)
    centers = np.sqrt(edges[:-1] * edges[1:])
    tilt = TILT_DB_PER_OCTAVE * np.log2(np.maximum(centers, 100.0) / 100.0)
    return bins, tilt.astype(np.float32)


class VizData:
    """Turns the raw capture into smoothed bars / scrolling peaks / a steady scope trace."""

    def __init__(self, capture: AudioCapture):
        self.cap = capture
        self.bands = np.zeros(N_BANDS, np.float32)
        self.wave: deque[float] = deque([0.0] * 400, maxlen=400)
        self.scope = np.zeros(400, np.float32)
        self._bins, self._tilt = _band_bins()
        self._win = np.hanning(1024).astype(np.float32)
        self._gain = 0.05
        self._db_ref = -20.0
        self._count = 0
        self._t = time.monotonic()
        self._slot_acc = 0.0

    @property
    def active(self) -> bool:
        return self.cap.fresh(0.25)

    def update(self):
        now = time.monotonic()
        dt = min(0.25, now - self._t)
        self._t = now
        fresh = self.cap.fresh(0.25)
        peaks, self._count = self.cap.peaks_since(self._count)

        # running loudness reference so quiet sources still fill the display
        cur = max(peaks) if peaks else 0.0
        self._gain = max(cur, self._gain * (0.5 ** (dt / 2.0)), 0.02)

        # scrolling waveform history: one value per 20 ms
        if fresh and peaks:
            for pk in peaks:
                self.wave.append(min(1.0, (pk / self._gain) ** 0.8))
            self._slot_acc = 0.0
        elif not fresh:
            self._slot_acc += dt
            while self._slot_acc >= 0.02:
                self.wave.append(0.0)
                self._slot_acc -= 0.02

        # spectrum bars (log-spaced bands 40 Hz - 7.6 kHz, relative to the recent loudest)
        if fresh:
            x = self.cap.latest(1024) * self._win
            mag = np.abs(np.fft.rfft(x))
            band = np.array([mag[b].max() for b in self._bins], np.float32)
            db = 20 * np.log10(band + 1e-9) + self._tilt
            self._db_ref = max(float(db.max()), self._db_ref - 6.0 * dt)
            target = np.clip((db - (self._db_ref - 48.0)) / 48.0, 0.0, 1.0) ** 1.4
        else:
            target = np.zeros(N_BANDS, np.float32)
        k_up = 1 - 0.25 ** (dt * 30)
        k_dn = 1 - 0.80 ** (dt * 30)
        self.bands += (target - self.bands) * np.where(target > self.bands, k_up, k_dn)

        # oscilloscope: trigger on a rising zero crossing so the trace stands still
        if fresh:
            x = self.cap.latest(1400)
            cross = np.where((x[:999] <= 0) & (x[1:1000] > 0))[0]
            i = int(cross[0]) if cross.size else 0
            tr = x[i:i + 400]
            if tr.size < 400:
                tr = np.pad(tr, (0, 400 - tr.size))
            self.scope = np.clip(tr / max(self._gain, 1e-3), -1, 1)
        else:
            self.scope *= 0.85


# ------------------------------------------------------------------- painters
def _with_alpha(c: QColor, a: float) -> QColor:
    c = QColor(c)
    c.setAlphaF(max(0.0, min(1.0, c.alphaF() * a)))
    return c


def paint_viz(p: QPainter, rect: QRectF, data: VizData, style: str, c1: QColor, c2: QColor,
              n_bars: int, alpha: float = 1.0, head: QColor | None = None):
    if alpha <= 0.01:
        return
    p.save()
    p.setClipRect(rect.adjusted(-2, -2, 2, 2))
    if style == "wave":
        _paint_wave(p, rect, data.wave, c1, c2, alpha, head)
    elif style == "scope":
        _paint_scope(p, rect, data.scope, c1, c2, alpha, head)
    else:
        _paint_bars(p, rect, data.bands, c1, c2, n_bars, alpha, head)
    p.restore()


def _paint_bars(p, rect, bands, c1, c2, n, alpha, head=None):
    if n >= len(bands):
        vals = np.interp(np.linspace(0, len(bands) - 1, n), np.arange(len(bands)), bands).tolist()
    else:
        vals = [float(g.max()) for g in np.array_split(bands, n)]
    cy = rect.center().y()
    half = rect.height() / 2
    slot = rect.width() / n
    bw = max(1.5, slot * 0.62)
    p.setPen(Qt.PenStyle.NoPen)
    up = QLinearGradient(QPointF(0, cy - half), QPointF(0, cy))
    up.setColorAt(0.0, _with_alpha(c2, alpha))
    up.setColorAt(1.0, _with_alpha(c1, alpha))
    down = QLinearGradient(QPointF(0, cy), QPointF(0, cy + half))
    down.setColorAt(0.0, _with_alpha(c1, alpha * 0.7))
    down.setColorAt(1.0, _with_alpha(c2, alpha * 0.12))
    for i, v in enumerate(vals):
        x = rect.left() + i * slot + (slot - bw) / 2
        h = max(1.2, v * (half - 1))
        rad = bw / 2.5
        p.setBrush(QBrush(up))
        p.drawRoundedRect(QRectF(x, cy - h, bw, h), rad, rad)
        if head is not None and h > 2.5:                           # bright tip, like a rain head
            p.setBrush(_with_alpha(head, alpha * 0.95))
            p.drawRoundedRect(QRectF(x, cy - h, bw, min(2.4, h)), rad, rad)
        p.setBrush(QBrush(down))                                   # mirrored reflection
        p.drawRoundedRect(QRectF(x, cy + 0.8, bw, h * 0.85), rad, rad)


def _paint_wave(p, rect, wave, c1, c2, alpha, head=None):
    step = 2.0
    vals = list(wave)[-max(2, int(rect.width() / step)):]
    cy = rect.center().y()
    half = rect.height() / 2 - 1
    x0 = rect.right() - (len(vals) - 1) * step
    path = QPainterPath()
    path.moveTo(x0, cy)
    for i, v in enumerate(vals):
        path.lineTo(x0 + i * step, cy - max(0.6, v * half))
    for i in range(len(vals) - 1, -1, -1):
        path.lineTo(x0 + i * step, cy + max(0.6, vals[i] * half))
    path.closeSubpath()
    grad = QLinearGradient(QPointF(rect.left(), 0), QPointF(rect.right(), 0))
    grad.setColorAt(0.0, _with_alpha(c1, 0.0))
    grad.setColorAt(0.35, _with_alpha(c1, alpha * 0.55))
    grad.setColorAt(1.0, _with_alpha(c2, alpha))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(grad))
    p.drawPath(path)
    p.setPen(QPen(_with_alpha(head or c2, alpha * 0.9), 1.2))   # "now" playhead
    p.drawLine(QPointF(rect.right(), rect.top() + 2), QPointF(rect.right(), rect.bottom() - 2))


def _paint_scope(p, rect, scope, c1, c2, alpha, head=None):
    n = len(scope)
    cy = rect.center().y()
    half = rect.height() / 2 - 2
    path = QPainterPath()
    for i, v in enumerate(scope):
        x = rect.left() + rect.width() * i / (n - 1)
        y = cy - float(v) * half
        if i == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)
    p.setBrush(Qt.BrushStyle.NoBrush)
    layers = (((6.0, 0.14, c1), (3.2, 0.35, c2), (1.3, 1.0, head)) if head is not None
              else ((6.0, 0.10, c2), (3.2, 0.28, c2), (1.4, 1.0, c1)))
    for width, a, col in layers:                                   # phosphor glow
        pen = QPen(_with_alpha(col, alpha * a), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPath(path)
