#!/usr/bin/env python3
"""Auto-hide + hover-only test: runs Ray's island off-screen with the demo player.

  python3 tests/test_autohide.py

Checks: no pill while paused; it fades in when playback starts; it stays a moment after a pause,
then fades out and hides; a click on the small pill does NOT pop it out (hover only); with
"hide_when_idle" off it stays up while paused. Nothing is shown on screen, nothing is recorded,
and your own settings file is not touched.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import QEvent, QPointF, Qt, qInstallMessageHandler  # noqa: E402
from PyQt6.QtGui import QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from rayplayer.config import Config  # noqa: E402
from rayplayer.demo import DemoVolume, make_demo_backend  # noqa: E402
from rayplayer.engine import Engine  # noqa: E402
from rayplayer.island import CH, CW, EW, HIDE_AFTER, Island  # noqa: E402

# the off-screen platform can't do masks/opacity/raise and says so on every frame: keep the output readable
qInstallMessageHandler(lambda mode, ctx, msg: None if "This plugin does not support" in msg
                       else sys.stderr.write(msg + "\n"))
app = QApplication(sys.argv[:1])
results = []


def check(name, ok, extra=""):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({extra})" if extra else ""))


def wait_until(cond, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    app.processEvents()
    return cond()


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        cfg = Config(Path(d) / "config.json")
        backend = make_demo_backend()
        cap = backend[0]
        cap.playing = False                                  # start paused
        engine = Engine(ROOT / "model", backend, DemoVolume())
        engine.start()
        isl = Island(engine, cfg, script=ROOT / "ray.py")
        isl.start(show=True)

        wait_until(lambda: False, 2.0)
        check("paused at start: no pill", not isl.isVisible())

        cap.playing = True
        t0 = time.monotonic()
        shown = wait_until(lambda: isl.isVisible() and isl.windowOpacity() > 0.99, 4.0)
        check("playback starts: pill fades in", shown, f"{time.monotonic() - t0:.1f}s")

        # hover only: a click on the collapsed pill must not pop it out
        pos = QPointF(EW / 2, CH / 2)
        for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
            ev = QMouseEvent(kind, pos, isl.mapToGlobal(pos), Qt.MouseButton.LeftButton,
                             Qt.MouseButton.LeftButton if kind == QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton,
                             Qt.KeyboardModifier.NoModifier)
            QApplication.sendEvent(isl, ev)
        wait_until(lambda: False, 0.6)
        check("click on the small pill: stays small (hover only)", isl.progress < 0.01 and isl._target == 0,
              f"progress {isl.progress:.2f}")
        assert CW < EW

        cap.playing = False
        t0 = time.monotonic()
        wait_until(lambda: False, HIDE_AFTER - 1.0)
        check("just paused: pill still there", isl.isVisible())
        hidden = wait_until(lambda: not isl.isVisible(), HIDE_AFTER + 3.0)
        check("paused a while: pill fades out and hides", hidden, f"{time.monotonic() - t0:.1f}s after pause")

        isl._set_hide_when_idle(False)
        shown = wait_until(lambda: isl.isVisible() and isl.windowOpacity() > 0.99, 2.0)
        check("hide_when_idle off: shown while paused", shown)
        isl._set_hide_when_idle(True)
        hidden = wait_until(lambda: not isl.isVisible(), 3.0)
        check("hide_when_idle back on: hides again", hidden)

        engine.stop()
    print("ALL PASS" if all(results) else "SOME FAILED")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
