#!/usr/bin/env python3
"""One-time converter: official YAMNet Keras weights (yamnet.h5) -> model/yamnet.npz.

Each layer's batch norm (center=True, scale=False, eps=1e-4) is folded into the
preceding convolution, so at runtime every layer is just  relu(conv(x) + bias).
Only this script needs h5py; the app itself needs only numpy.

Usage:  python3 tools/convert_yamnet.py /path/to/yamnet.h5 [model/yamnet.npz]
Source: https://storage.googleapis.com/audioset/yamnet.h5 (tensorflow/models, audioset/yamnet)
"""
import sys
from pathlib import Path

import h5py
import numpy as np

EPS = 1e-4
N_LAYERS = 14


def bn_fold(f, prefix):
    g = f[prefix][prefix]
    beta = g["beta:0"][()]
    mean = g["moving_mean:0"][()]
    var = g["moving_variance:0"][()]
    inv = 1.0 / np.sqrt(var + EPS)
    return inv.astype(np.float32), (beta - mean * inv).astype(np.float32)


def main():
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / "model" / "yamnet.npz"
    out = {}
    with h5py.File(src, "r") as f:
        # layer1: full 3x3 conv, 1 -> 32 channels
        k = f["layer1/conv"]["layer1/conv"]["kernel:0"][()]          # (3,3,1,32)
        scale, bias = bn_fold(f, "layer1/conv/bn")
        out["l1_w"] = (k * scale).astype(np.float32)
        out["l1_b"] = bias
        for i in range(2, N_LAYERS + 1):
            dn = f"layer{i}/depthwise_conv"
            dk = f[dn][dn]["depthwise_kernel:0"][()][:, :, :, 0]    # (3,3,C)
            s, b = bn_fold(f, dn + "/bn")
            out[f"l{i}_dw"] = (dk * s).astype(np.float32)
            out[f"l{i}_db"] = b
            pn = f"layer{i}/pointwise_conv"
            pk = f[pn][pn]["kernel:0"][()][0, 0]                      # (C, C2)
            s, b = bn_fold(f, pn + "/bn")
            out[f"l{i}_pw"] = (pk * s[None, :]).astype(np.float32)
            out[f"l{i}_pb"] = b
        out["logits_w"] = f["logits"]["logits"]["kernel:0"][()].astype(np.float32)  # (1024,521)
        out["logits_b"] = f["logits"]["logits"]["bias:0"][()].astype(np.float32)
    dst.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(dst, **out)
    print(f"wrote {dst} ({dst.stat().st_size / 1e6:.1f} MB, {sum(v.size for v in out.values()) / 1e6:.2f} M params)")


if __name__ == "__main__":
    main()
