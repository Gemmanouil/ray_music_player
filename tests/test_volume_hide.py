#!/usr/bin/env python3
"""Volume control + "Hide Ray" test: runs Ray's island off-screen with the demo player and a
pretend volume (your real volume and settings file are never touched).

  python3 tests/test_volume_hide.py
"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt, qInstallMessageHandler  # noqa: E402
from PyQt6.QtGui import QEnterEvent, QMouseEvent, QWheelEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from rayplayer.config import Config  # noqa: E402
from rayplayer.demo import DemoVolume, make_demo_backend  # noqa: E402
from rayplayer.engine import Engine  # noqa: E402
from rayplayer.island import CH, EW, Island  # noqa: E402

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


def wheel(isl, notches):
    pos = QPointF(EW / 2, CH / 2)
    ev = QWheelEvent(pos, isl.mapToGlobal(pos), QPoint(), QPoint(0, 120 * notches), Qt.MouseButton.NoButton,
                     Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(isl, ev)


def click(isl, pos, release=True):
    kinds = [QEvent.Type.MouseButtonPress] + ([QEvent.Type.MouseButtonRelease] if release else [])
    for kind in kinds:
        ev = QMouseEvent(kind, pos, isl.mapToGlobal(pos), Qt.MouseButton.LeftButton,
                         Qt.MouseButton.LeftButton if kind == QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton,
                         Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(isl, ev)


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        cfg = Config(Path(d) / "config.json")
        backend = make_demo_backend()
        vol = DemoVolume()
        engine = Engine(ROOT / "model", backend, vol)
        engine.start()
        isl = Island(engine, cfg, script=ROOT / "ray.py")
        isl.start(show=True)
        wait_until(lambda: isl.isVisible() and isl.windowOpacity() > 0.99 and vol.available, 5.0)
        start = vol.level
        check("volume read", start is not None, f"{start}")

        wheel(isl, 2)
        wait_until(lambda: abs(vol._v - (start + 0.10)) < 1e-6, 2.0)
        check("wheel up 2 notches: +10 %", abs(vol._v - (start + 0.10)) < 1e-6, f"{vol._v:.2f}")
        check("small pill shows the volume", isl._pill_text() and time.monotonic() - isl._vol_flash < 1.6)
        wheel(isl, -1)
        wait_until(lambda: abs(vol._v - (start + 0.05)) < 1e-6, 2.0)
        check("wheel down 1 notch: -5 %", abs(vol._v - (start + 0.05)) < 1e-6, f"{vol._v:.2f}")

        isl._animate_to(1)
        wait_until(lambda: isl.progress > 0.99 and not isl._vol_rect.isEmpty() and "mute" in isl._btns, 2.0)
        r = isl._vol_rect
        click(isl, QPointF(r.left() + r.width() * 0.25, r.center().y()))
        wait_until(lambda: abs(vol._v - 0.25) < 0.02, 2.0)
        check("click on the slider at 1/4: volume 25 %", abs(vol._v - 0.25) < 0.02, f"{vol._v:.2f}")

        c, _ = isl._btns["mute"]
        click(isl, c)
        wait_until(lambda: vol._m, 2.0)
        check("speaker button mutes", vol._m and vol.muted)
        click(isl, c)
        wait_until(lambda: not vol._m, 2.0)
        check("again: unmutes", not vol._m and not vol.muted)
        ok = isl.snapshot(str(Path(d) / "x.png"), True)
        check("panel renders with the volume control", ok)
        if len(sys.argv) > 1:
            isl.snapshot(sys.argv[1], True)

        isl._animate_to(0)
        wait_until(lambda: isl.progress < 0.01, 2.0)
        isl._set_hidden(True)
        gone = lambda: not isl.isVisible() or isl.windowOpacity() < 0.01      # noqa: E731
        check("Hide Ray: invisible while music plays", wait_until(gone, 3.0) and backend[0].playing)
        check("hidden is saved", Config(cfg.path)["hidden"] is True)
        wait_until(lambda: False, 1.5)
        check("stays hidden", gone())

        # hover over its spot: it fades back in (and pops out); leave: it vanishes again
        isl._peek_block = False
        isl.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, True)
        QApplication.sendEvent(isl, QEnterEvent(QPointF(EW / 2, CH / 2), QPointF(EW / 2, CH / 2),
                                                isl.mapToGlobal(QPointF(EW / 2, CH / 2))))
        peek = wait_until(lambda: isl.windowOpacity() > 0.99 and isl.progress > 0.99, 3.0)
        check("hover its spot: back and popped out", peek, f"opacity {isl.windowOpacity():.2f}")
        isl.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
        QApplication.sendEvent(isl, QEvent(QEvent.Type.Leave))
        check("move away: invisible again", wait_until(gone, 4.0))
        check("still hidden (setting kept)", Config(cfg.path)["hidden"] is True)

        isl.remote("show")
        shown = wait_until(lambda: isl.isVisible() and isl.windowOpacity() > 0.99, 3.0)
        check("opened again: back", shown and Config(cfg.path)["hidden"] is False)
        isl.remote("toggle")
        check("toggle: hides", wait_until(lambda: isl.windowOpacity() < 0.01, 3.0))
        isl.remote("toggle")
        check("toggle: shows", wait_until(lambda: isl.isVisible() and isl.windowOpacity() > 0.99, 3.0))
        engine.stop()
    print("ALL PASS" if all(results) else "SOME FAILED")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
