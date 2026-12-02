#!/usr/bin/env python3
"""Regenerate the README screenshots in assets/screenshots/ (off-screen, demo mode).

  python3 tools/make_screenshots.py
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "screenshots"
SHOTS = [  # name, style, colors, popped out?
    ("pill", "bars", "mono", False),
    ("bars", "bars", "mono", True),
    ("wave", "wave", "mono", True),
    ("scope", "scope", "mono", True),
    ("system", "bars", "system", True),
    ("goingdark", "bars", "goingdark", True),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    for name, style, colors, expanded in SHOTS:
        cmd = [sys.executable, str(ROOT / "ray.py"), "--demo", "--style", style, "--colors", colors,
               "--snapshot", str(OUT / f"{name}.png"), "--wait", "5"] + (["--expanded"] if expanded else [])
        subprocess.run(cmd, env=env, check=True)


if __name__ == "__main__":
    main()
