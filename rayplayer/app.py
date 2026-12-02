"""Ray Music Player: command line + startup."""
from __future__ import annotations

import argparse
import getpass
import os
import signal
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QLockFile, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from . import __version__
from .colors import COLOR_MODES
from .config import APP_ID, Config
from .engine import Engine
from .island import Island
from .visuals import STYLES

ROOT = Path(__file__).resolve().parent.parent


def _lock_path() -> str:
    base = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    try:
        user = getpass.getuser()
    except Exception:
        user = "user"
    return str(Path(base) / f"{APP_ID}-{user}.lock")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="ray", description="Ray Music Player: a live waveform island at the top of your "
                                "screen that tells music from talk and silence.")
    ap.add_argument("--demo", action="store_true",
                    help="built-in synth loop + fake player (nothing real is captured)")
    ap.add_argument("--colors", choices=[k for k, _ in COLOR_MODES], help="color preset for this run")
    ap.add_argument("--style", choices=[k for k, _ in STYLES], help="look for this run")
    ap.add_argument("--snapshot", metavar="PNG", help="render the island to a PNG after --wait seconds, then exit")
    ap.add_argument("--expanded", action="store_true", help="with --snapshot: render the popped-out panel")
    ap.add_argument("--wait", type=float, default=4.0, help="seconds to listen before --snapshot (default 4)")
    ap.add_argument("--version", action="version", version=f"Ray Music Player {__version__}")
    args = ap.parse_args(argv)

    QApplication.setApplicationName("Ray Music Player")
    QApplication.setDesktopFileName(APP_ID)
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    icon = ROOT / "assets" / "ray.svg"
    app.setWindowIcon(QIcon(str(icon)))

    lock = None
    if not args.snapshot:
        lock = QLockFile(_lock_path())
        if not lock.tryLock(100):
            print("Ray is already running.", file=sys.stderr)
            return 0

    cfg = Config()
    if args.colors:
        cfg["colors"] = args.colors
    if args.style:
        cfg["style"] = args.style

    backend = None
    if args.demo:
        from .demo import make_demo_backend
        backend = make_demo_backend()
    engine = Engine(ROOT / "model", backend)
    engine.start()

    island = Island(engine, cfg, script=ROOT / "ray.py", icon=icon)
    island.start(show=not args.snapshot)
    if args.snapshot:
        def shot():
            ok = island.snapshot(args.snapshot, args.expanded)
            print(f"{'wrote' if ok else 'FAILED to write'} {args.snapshot}  "
                  f"[{engine.detector.state.label}] {engine.detector.state.top[:3]}")
            app.quit()
        QTimer.singleShot(int(args.wait * 1000), shot)

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    pump = QTimer(interval=250, timeout=lambda: None)    # lets Python notice Ctrl+C / SIGTERM
    pump.start()

    rc = app.exec()
    engine.stop()
    if lock is not None:
        lock.unlock()
    return rc
