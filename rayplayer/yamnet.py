"""YAMNet (Google's AudioSet sound classifier) in plain numpy.

A faithful port of tensorflow/models research/audioset/yamnet:
  - features: 25 ms periodic-Hann STFT (fft 512) every 10 ms -> 64 HTK-mel bands
    125..7500 Hz -> log(mel + 0.001), patches of 96 frames (0.96 s)
  - net: MobileNet-v1 (1 full conv + 13 depthwise-separable convs, TF 'same'
    padding), global average pool, dense 1024 -> 521, sigmoid
Batch norm is pre-folded into the weights by tools/convert_yamnet.py.
Runs fully offline on the CPU: ~3.7 M parameters, a few ms per 0.96 s patch.
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000
WIN = 400            # 25 ms
HOP = 160            # 10 ms
NFFT = 512
PATCH_FRAMES = 96
MEL_BANDS = 64
PATCH_SAMPLES = WIN + HOP * (PATCH_FRAMES - 1)   # 15600 samples = 0.975 s

# (stride, out_channels) for layers 2..14; layer1 is a full conv, stride 2, 32 ch
_SEP_STRIDES = [1, 2, 1, 2, 1, 2, 1, 1, 1, 1, 1, 2, 1]


def _mel_matrix(num_mel=MEL_BANDS, num_spec=NFFT // 2 + 1, sr=SAMPLE_RATE, lo=125.0, hi=7500.0):
    """Same as tf.signal.linear_to_mel_weight_matrix (HTK mel, DC row zeroed)."""
    def hz_to_mel(f):
        return 1127.0 * np.log1p(np.asarray(f, dtype=np.float64) / 700.0)

    lin = np.linspace(0.0, sr / 2.0, num_spec)[1:]
    spec_mel = hz_to_mel(lin)[:, None]
    edges = np.linspace(hz_to_mel(lo), hz_to_mel(hi), num_mel + 2)
    lower, center, upper = edges[:-2], edges[1:-1], edges[2:]
    lower_slopes = (spec_mel - lower) / (center - lower)
    upper_slopes = (upper - spec_mel) / (upper - center)
    w = np.maximum(0.0, np.minimum(lower_slopes, upper_slopes))
    return np.pad(w, [[1, 0], [0, 0]]).astype(np.float32)          # (257, 64)


def _same_pad(n, stride, k=3):
    out = -(-n // stride)
    total = max((out - 1) * stride + k - n, 0)
    return out, total // 2, total - total // 2


class YAMNet:
    def __init__(self, model_dir: str | Path):
        model_dir = Path(model_dir)
        w = np.load(model_dir / "yamnet.npz")
        self.w = {k: w[k] for k in w.files}
        with open(model_dir / "yamnet_class_map.csv", newline="") as fh:
            rows = list(csv.reader(fh))[1:]
        self.class_names = [r[2] for r in rows]
        self._mel = _mel_matrix()
        n = np.arange(WIN)
        self._window = (0.5 - 0.5 * np.cos(2.0 * np.pi * n / WIN)).astype(np.float32)  # periodic Hann

    # ---------------------------------------------------------------- features
    def log_mel(self, wave: np.ndarray) -> np.ndarray:
        """wave: float32 mono 16 kHz, len >= PATCH_SAMPLES -> (frames, 64)."""
        wave = np.asarray(wave, dtype=np.float32)
        n_frames = 1 + (len(wave) - WIN) // HOP
        idx = np.arange(WIN)[None, :] + HOP * np.arange(n_frames)[:, None]
        frames = wave[idx] * self._window
        mag = np.abs(np.fft.rfft(frames, n=NFFT, axis=1)).astype(np.float32)
        return np.log(mag @ self._mel + 0.001)

    # ------------------------------------------------------------------ layers
    @staticmethod
    def _pad(x, stride):
        _, h, w_, _ = x.shape
        ho, ph0, ph1 = _same_pad(h, stride)
        wo, pw0, pw1 = _same_pad(w_, stride)
        return np.pad(x, [[0, 0], [ph0, ph1], [pw0, pw1], [0, 0]]), ho, wo

    def _conv_full(self, x, k, b, stride):
        xp, ho, wo = self._pad(x, stride)
        cols = [xp[:, i:i + stride * ho:stride, j:j + stride * wo:stride, :]
                for i in range(3) for j in range(3)]
        patches = np.concatenate(cols, axis=-1)                     # (N,ho,wo,9*Cin)
        y = patches @ k.reshape(-1, k.shape[-1]) + b
        return np.maximum(y, 0.0)

    def _conv_dw(self, x, k, b, stride):
        xp, ho, wo = self._pad(x, stride)
        y = np.zeros((x.shape[0], ho, wo, x.shape[3]), dtype=np.float32)
        for i in range(3):
            for j in range(3):
                y += xp[:, i:i + stride * ho:stride, j:j + stride * wo:stride, :] * k[i, j]
        return np.maximum(y + b, 0.0)

    @staticmethod
    def _conv_pw(x, k, b):
        return np.maximum(x @ k + b, 0.0)

    # ----------------------------------------------------------------- forward
    def forward_patches(self, patches: np.ndarray) -> np.ndarray:
        """patches: (N, 96, 64) log-mel -> (N, 521) sigmoid scores."""
        w = self.w
        x = patches.astype(np.float32)[..., None]                   # (N,96,64,1)
        x = self._conv_full(x, w["l1_w"], w["l1_b"], 2)
        for i, s in enumerate(_SEP_STRIDES, start=2):
            x = self._conv_dw(x, w[f"l{i}_dw"], w[f"l{i}_db"], s)
            x = self._conv_pw(x, w[f"l{i}_pw"], w[f"l{i}_pb"])
        emb = x.mean(axis=(1, 2))                                    # (N,1024)
        logits = emb @ w["logits_w"] + w["logits_b"]
        return 1.0 / (1.0 + np.exp(-np.clip(logits, -60.0, 60.0)))

    def classify(self, wave: np.ndarray) -> np.ndarray:
        """Score the most recent 0.975 s of a 16 kHz mono wave -> (521,) scores."""
        wave = np.asarray(wave, dtype=np.float32)
        if len(wave) < PATCH_SAMPLES:
            wave = np.pad(wave, (PATCH_SAMPLES - len(wave), 0))
        mel = self.log_mel(wave[-PATCH_SAMPLES:])
        return self.forward_patches(mel[None, :PATCH_FRAMES])[0]

    def top(self, scores: np.ndarray, k=5):
        order = np.argsort(scores)[::-1][:k]
        return [(self.class_names[i], float(scores[i])) for i in order]
