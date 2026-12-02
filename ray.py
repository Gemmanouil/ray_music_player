#!/usr/bin/env python3
"""Ray Music Player.

    python3 ray.py            start Ray (top-middle of your screen; hover to pop it out)
    python3 ray.py --demo     try it with a built-in synth loop
    python3 ray.py --help     all options
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if sys.platform.startswith("linux") and os.environ.get("XDG_SESSION_TYPE") == "wayland":
    # Wayland doesn't let ordinary windows choose their position; run through XWayland
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

from rayplayer.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
