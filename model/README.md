# YAMNet model files

Ray recognises music, speech and other sounds with **YAMNet**, Google's audio event
classifier trained on [AudioSet](https://research.google.com/audioset/) (521 classes,
MobileNet-v1, about 3.7 M parameters).

| File | What it is |
|---|---|
| `yamnet.npz` | YAMNet weights in numpy format (13.9 MB) |
| `yamnet_class_map.csv` | the 521 class names, unchanged from upstream |
| `LICENSE-YAMNET.txt` | Apache License 2.0, which covers both files above |

## Where they come from

* Weights: <https://storage.googleapis.com/audioset/yamnet.h5>
  (sha256 `13c3308955bbfaef262f175ac9c40e47b134573a93984f009220dd7cc12a1744`)
* Class map: <https://github.com/tensorflow/models/blob/master/research/audioset/yamnet/yamnet_class_map.csv>
  (sha256 `cdf24d193e196d9e95912a2667051ae203e92a2ba09449218ccb40ef787c6df2`)
* Upstream project: <https://github.com/tensorflow/models/tree/master/research/audioset/yamnet>,
  Copyright Google LLC, Apache License 2.0.

## What was changed

`tools/convert_yamnet.py` reads the Keras `.h5` file and writes `yamnet.npz`. Each batch-norm
layer (center=True, scale=False, eps=1e-4) is folded into the convolution before it, so every
layer becomes `relu(conv(x) + bias)`. The network itself, its weights and its outputs are
otherwise unchanged. `rayplayer/yamnet.py` re-implements YAMNet's feature extraction and
network in plain numpy, so neither TensorFlow nor a GPU is needed.

To rebuild it yourself:

```bash
pip install h5py
curl -LO https://storage.googleapis.com/audioset/yamnet.h5
python3 tools/convert_yamnet.py yamnet.h5 model/yamnet.npz
python3 tests/test_yamnet.py
```

The AudioSet ontology (where the class names come from) is published by Google under
CC BY-SA 4.0.
