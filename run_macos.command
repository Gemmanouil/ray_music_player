#!/bin/bash
# Ray Music Player for macOS - double-click to start.
# First time only:   python3 -m pip install -r requirements.txt   (and set up BlackHole, see README)
cd "$(dirname "$0")" || exit 1
nohup python3 ray.py "$@" >/dev/null 2>&1 &
echo "Ray is running at the top of your screen. You can close this window."
