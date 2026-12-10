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
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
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


def _server_name() -> str:
    try:
        user = getpass.getuser()
    except Exception:
        user = "user"
    return f"{APP_ID}-{user}"


def _tell_running(msg: str) -> bool:
    """Send a word ("show" / "hide" / "toggle") to the Ray that is already running."""
    sock = QLocalSocket()
    sock.connectToServer(_server_name())
    if not sock.waitForConnected(1000):
        return False
    sock.write(msg.encode() + b"\n")
    sock.flush()
    sock.waitForBytesWritten(1000)
    sock.disconnectFromServer()
    return True


def _listen(island: Island) -> QLocalServer:
    server = QLocalServer()
    QLocalServer.removeServer(_server_name())          # a stale socket left by a crash
    server.listen(_server_name())

    def on_conn():
        while server.hasPendingConnections():
            sock = server.nextPendingConnection()

            def read(s=sock):
                for word in bytes(s.readAll()).decode(errors="ignore").split():
                    island.remote(word)
            sock.readyRead.connect(read)
            sock.disconnected.connect(sock.deleteLater)
    server.newConnection.connect(on_conn)
    return server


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
    ap.add_argument("--hide", action="store_true", help="hide Ray completely (also while music plays)")
    ap.add_argument("--show", action="store_true", help="bring a hidden Ray back (the default when you open Ray)")
    ap.add_argument("--toggle", action="store_true", help="hide / show Ray (handy for a keyboard shortcut)")
    ap.add_argument("--autostart", action="store_true", help=argparse.SUPPRESS)   # login start: stay hidden if hidden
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
            word = "hide" if args.hide else "toggle" if args.toggle else None if args.autostart else "show"
            if word and _tell_running(word):
                return 0
            print("Ray is already running.", file=sys.stderr)
            return 0

    cfg = Config()
    if args.colors:
        cfg["colors"] = args.colors
    if args.style:
        cfg["style"] = args.style
    if not args.snapshot and not args.autostart and (args.hide or args.show or cfg["hidden"]):
        cfg["hidden"] = bool(args.hide)     # opening Ray by hand brings it back; a login start doesn't
        cfg.save()

    backend = volume = None
    if args.demo:
        from .demo import DemoVolume, make_demo_backend
        backend, volume = make_demo_backend(), DemoVolume()
    engine = Engine(ROOT / "model", backend, volume)
    engine.start()

    island = Island(engine, cfg, script=ROOT / "ray.py", icon=icon)
    island.start(show=not args.snapshot)
    server = None if args.snapshot else _listen(island)
    if not args.snapshot and not args.autostart and not cfg["hidden"]:
        island.remote("show")                # started by hand: show the pill for a moment, even if idle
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
