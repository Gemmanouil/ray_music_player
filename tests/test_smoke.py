#!/usr/bin/env python3
"""End-to-end smoke test: start Ray off-screen in demo mode and render every look and color preset.

  python3 tests/test_smoke.py

Each render must succeed, and the detector must call the built-in demo loop MUSIC.
Nothing is shown on screen and nothing real is recorded.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = [
    ("bars", "mono", False), ("bars", "mono", True), ("wave", "mono", True),
    ("scope", "mono", True), ("bars", "system", True), ("bars", "goingdark", True),
]


def main() -> int:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    ok = True
    with tempfile.TemporaryDirectory() as d:
        for style, colors, expanded in CASES:
            out = Path(d) / f"{style}-{colors}-{int(expanded)}.png"
            cmd = [sys.executable, str(ROOT / "ray.py"), "--demo", "--style", style, "--colors", colors,
                   "--snapshot", str(out), "--wait", "4"] + (["--expanded"] if expanded else [])
            r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=90)
            good = r.returncode == 0 and out.exists() and out.stat().st_size > 1000 and "[MUSIC]" in r.stdout
            ok &= good
            view = "popped out" if expanded else "pill"
            print(f"[{'PASS' if good else 'FAIL'}] {style:5s} {colors:9s} {view:10s} "
                  + (r.stdout.strip().split("  ", 1)[-1][:70] if good else (r.stdout + r.stderr)[-400:]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
