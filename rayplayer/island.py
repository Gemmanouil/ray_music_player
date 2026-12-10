"""The island: a small pill at the top-middle of the screen that pops out on hover.

With "hide_when_idle" (default) there is no pill at all while nothing is playing: it fades in
when a player starts (or music is heard) and fades out a few seconds after it stops.
"Hide Ray" makes the pill invisible (also while music plays); hovering where it sits brings it back
for as long as the pointer stays there.
The mouse wheel over the pill, or the slider in the panel, sets the computer's volume."""
from __future__ import annotations

import math
import time
from pathlib import Path

from PyQt6.QtCore import (QEasingCurve, QEvent, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, Qt, QTimer,
                          QUrl, QVariantAnimation)
from PyQt6.QtGui import (QActionGroup, QBrush, QColor, QCursor, QFont, QFontMetricsF, QGuiApplication,
                         QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRegion)
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PyQt6.QtWidgets import QMenu, QToolTip, QWidget

from .colors import COLOR_MODES, make_colors, menu_stylesheet
from .config import Config, autostart_enabled, set_autostart
from .engine import Engine
from .players import LOOP_CYCLE, Player
from .visuals import STYLES, VizData, paint_viz

CW, CH = 320, 34            # collapsed pill: song title + waveform
EW, EH = 480, 212           # popped-out panel (= window size; the rest is masked off)

LABELS = {"QUIET": "QUIET", "MUSIC": "MUSIC", "TALK": "TALK", "MIXED": "MUSIC + TALK", "SOUND": "SOUND"}
ELIDE = Qt.TextElideMode.ElideRight
HIDE_AFTER = 3.0           # auto-hide: seconds after playback stops before the pill fades away
SHOW_FOR = 4.0             # opened by hand while nothing plays: how long the pill stays up
VOL_STEP = 0.05            # one mouse-wheel notch = 5 %
VOL_SHOW = 1.6             # the collapsed pill shows "Volume 45%" this long after a wheel turn
NO_PEN = Qt.PenStyle.NoPen
NO_BRUSH = Qt.BrushStyle.NoBrush


def _lerp(a, b, t):
    return a + (b - a) * t


def _clamp(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def _fade(c: QColor, a: float) -> QColor:
    c = QColor(c)
    c.setAlphaF(_clamp(c.alphaF() * a))
    return c


def _pill_path(r: QRectF, rad: float) -> QPainterPath:
    """Square top (flush with the screen edge), rounded bottom corners."""
    p = QPainterPath()
    p.moveTo(r.left(), r.top())
    p.lineTo(r.right(), r.top())
    p.lineTo(r.right(), r.bottom() - rad)
    p.arcTo(QRectF(r.right() - 2 * rad, r.bottom() - 2 * rad, 2 * rad, 2 * rad), 0, -90)
    p.lineTo(r.left() + rad, r.bottom())
    p.arcTo(QRectF(r.left(), r.bottom() - 2 * rad, 2 * rad, 2 * rad), 270, -90)
    p.closeSubpath()
    return p


def _edge_path(r: QRectF, rad: float) -> QPainterPath:
    """Outline of the sides and bottom only (no line along the screen edge)."""
    p = QPainterPath()
    p.moveTo(r.left(), r.top())
    p.lineTo(r.left(), r.bottom() - rad)
    p.arcTo(QRectF(r.left(), r.bottom() - 2 * rad, 2 * rad, 2 * rad), 180, 90)
    p.lineTo(r.right() - rad, r.bottom())
    p.arcTo(QRectF(r.right() - 2 * rad, r.bottom() - 2 * rad, 2 * rad, 2 * rad), 270, 90)
    p.lineTo(r.right(), r.top())
    return p


# ------------------------------------------------------------------------ icons
def _icon_play(p, c, s, col):
    path = QPainterPath()
    path.moveTo(c.x() - s * 0.42, c.y() - s * 0.82)
    path.lineTo(c.x() + s * 0.82, c.y())
    path.lineTo(c.x() - s * 0.42, c.y() + s * 0.82)
    path.closeSubpath()
    p.setPen(NO_PEN)
    p.setBrush(col)
    p.drawPath(path)


def _icon_pause(p, c, s, col):
    p.setPen(NO_PEN)
    p.setBrush(col)
    w, h = s * 0.4, s * 1.55
    for dx in (-0.5, 0.5):
        p.drawRoundedRect(QRectF(c.x() + dx * s - w / 2, c.y() - h / 2, w, h), 1.3, 1.3)


def _icon_skip(p, c, s, col, back: bool):
    d = -1 if back else 1
    path = QPainterPath()
    path.moveTo(c.x() - d * s * 0.75, c.y() - s * 0.8)
    path.lineTo(c.x() + d * s * 0.5, c.y())
    path.lineTo(c.x() - d * s * 0.75, c.y() + s * 0.8)
    path.closeSubpath()
    p.setPen(NO_PEN)
    p.setBrush(col)
    p.drawPath(path)
    bx = c.x() + d * s * 0.66
    p.drawRoundedRect(QRectF(bx - s * 0.15, c.y() - s * 0.8, s * 0.3, s * 1.6), 1.0, 1.0)


def _icon_repeat(p, c, s, col, track: bool, font: QFont):
    pen = QPen(col, 1.7)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(NO_BRUSH)
    w, h = s * 1.15, s * 0.68
    r = h * 0.8
    x, y = c.x(), c.y()
    top = QPainterPath()
    top.moveTo(x - w, y + h * 0.15)
    top.lineTo(x - w, y - h + r)
    top.quadTo(x - w, y - h, x - w + r, y - h)
    top.lineTo(x + w * 0.55, y - h)
    p.drawPath(top)
    p.drawPolyline([QPointF(x + w * 0.55 - 3, y - h - 3), QPointF(x + w * 0.55, y - h),
                    QPointF(x + w * 0.55 - 3, y - h + 3)])
    bot = QPainterPath()
    bot.moveTo(x + w, y - h * 0.15)
    bot.lineTo(x + w, y + h - r)
    bot.quadTo(x + w, y + h, x + w - r, y + h)
    bot.lineTo(x - w * 0.55, y + h)
    p.drawPath(bot)
    p.drawPolyline([QPointF(x - w * 0.55 + 3, y + h - 3), QPointF(x - w * 0.55, y + h),
                    QPointF(x - w * 0.55 + 3, y + h + 3)])
    if track:
        p.setFont(font)
        p.drawText(QRectF(x - 6, y - 6, 12, 12), Qt.AlignmentFlag.AlignCenter, "1")


def _icon_gear(p, c, s, col):
    pen = QPen(col, s * 0.34)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setPen(pen)
    p.setBrush(NO_BRUSH)
    p.drawEllipse(c, s * 0.55, s * 0.55)
    for k in range(8):
        ang = k * math.pi / 4
        p.drawLine(QPointF(c.x() + math.cos(ang) * s * 0.68, c.y() + math.sin(ang) * s * 0.68),
                   QPointF(c.x() + math.cos(ang) * s * 1.0, c.y() + math.sin(ang) * s * 1.0))


def _icon_style(p, c, rad, c1, c2, ring):
    rect = QRectF(c.x() - rad, c.y() - rad, 2 * rad, 2 * rad)
    p.setPen(NO_PEN)
    p.setBrush(c1)
    p.drawPie(rect, 90 * 16, 180 * 16)
    p.setBrush(c2)
    p.drawPie(rect, 270 * 16, 180 * 16)
    p.setPen(QPen(ring, 1.0))
    p.setBrush(NO_BRUSH)
    p.drawEllipse(rect)


def _icon_speaker(p, c, s, col, level: float, muted: bool):
    p.setPen(NO_PEN)
    p.setBrush(col)
    body = QPainterPath()
    x, y = c.x() - s * 0.45, c.y()
    body.moveTo(x - s * 0.55, y - s * 0.32)
    body.lineTo(x - s * 0.15, y - s * 0.32)
    body.lineTo(x + s * 0.35, y - s * 0.8)
    body.lineTo(x + s * 0.35, y + s * 0.8)
    body.lineTo(x - s * 0.15, y + s * 0.32)
    body.lineTo(x - s * 0.55, y + s * 0.32)
    body.closeSubpath()
    p.drawPath(body)
    pen = QPen(col, 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(NO_BRUSH)
    ox = x + s * 0.6
    if muted:
        d = s * 0.38
        p.drawLine(QPointF(ox + s * 0.15, y - d), QPointF(ox + s * 0.15 + 2 * d, y + d))
        p.drawLine(QPointF(ox + s * 0.15, y + d), QPointF(ox + s * 0.15 + 2 * d, y - d))
        return
    for k, need in ((1, 0.01), (2, 0.5)):
        if level >= need:
            rr = s * 0.42 * k
            p.drawArc(QRectF(ox - rr, y - rr, 2 * rr, 2 * rr), -50 * 16, 100 * 16)


# ------------------------------------------------------------------- platform
def _x11_premap(wid: int):
    """Before the window is first shown: ask to be on every virtual desktop and to stay out of
    the taskbar/pager. Window managers read these properties when they take a window on, and Qt
    keeps atoms it doesn't manage when it adds its own (stay-on-top) state."""
    try:
        from Xlib import Xatom, display
    except ImportError:
        return
    try:
        d = display.Display()
        win = d.create_resource_object("window", wid)
        skip = [d.intern_atom("_NET_WM_STATE_SKIP_TASKBAR"), d.intern_atom("_NET_WM_STATE_SKIP_PAGER")]
        win.change_property(d.intern_atom("_NET_WM_STATE"), Xatom.ATOM, 32, skip)
        win.change_property(d.intern_atom("_NET_WM_DESKTOP"), Xatom.CARDINAL, 32, [0xFFFFFFFF])
        d.flush()
        d.close()
    except Exception:
        pass


def _x11_sticky(wid: int):
    """Same requests for an already-shown window (backup), and clear "demands attention" so a
    taskbar never flashes for Ray."""
    try:
        from Xlib import X, display, protocol
    except ImportError:
        return
    try:
        d = display.Display()
        root = d.screen().root
        win = d.create_resource_object("window", wid)

        def send(atom, data):
            ev = protocol.event.ClientMessage(window=win, client_type=d.intern_atom(atom),
                                              data=(32, (list(data) + [0] * 5)[:5]))
            root.send_event(ev, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)

        send("_NET_WM_DESKTOP", [0xFFFFFFFF, 2])
        send("_NET_WM_STATE", [1, d.intern_atom("_NET_WM_STATE_SKIP_TASKBAR"),
                               d.intern_atom("_NET_WM_STATE_SKIP_PAGER"), 2])
        send("_NET_WM_STATE", [0, d.intern_atom("_NET_WM_STATE_DEMANDS_ATTENTION"), 0, 2])
        d.flush()
        d.close()
    except Exception:
        pass


def _mac_tweaks(view_ptr: int):
    """No Dock icon; visible on every Space and next to full-screen apps (needs pyobjc)."""
    try:
        import objc
        from AppKit import NSApp
        NSApp.setActivationPolicy_(1)                       # NSApplicationActivationPolicyAccessory
        view = objc.objc_object(c_void_p=view_ptr)
        view.window().setCollectionBehavior_(1 | 16 | 256)  # all Spaces | stationary | fullscreen aux
    except Exception:
        pass


# ------------------------------------------------------------------------ widget
class Island(QWidget):
    def __init__(self, engine: Engine, cfg: Config, script: Path, icon: Path | None = None):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        mac_attr = getattr(Qt.WidgetAttribute, "WA_MacAlwaysShowToolWindow", None)
        if mac_attr is not None:
            self.setAttribute(mac_attr)
        self.setMouseTracking(True)
        self.setWindowTitle("Ray")
        self.resize(EW, EH)

        self.engine, self.cfg, self.script, self.icon = engine, cfg, script, icon
        self.viz = VizData(engine.capture)
        self.colors = make_colors(cfg["colors"])
        self.det = engine.detector.state
        self.player: Player | None = None
        self.progress = 0.0
        self._target = 0
        self._btns: dict[str, tuple[QPointF, float]] = {}
        self._hover_btn = ""
        self._menu_open = False
        self._art: dict[str, QPixmap | None] = {}
        self._art_scaled: dict[str, QPixmap] = {}
        self._art_pending: set[str] = set()
        self._nam = QNetworkAccessManager(self)
        self._screen_geo = QRect()
        self._shown = False                  # what auto-hide wants (the pill is on screen or fading in)
        self._ghost = False                  # "Hide Ray": on screen but invisible until hovered
        self._peek_block = False             # just hidden from the menu: no peeking until the pointer leaves
        self._last_play = -1e9               # monotonic time something was last playing
        self._vol_drag = False
        self._vol_flash = -1e9               # monotonic time of the last wheel turn
        self._vol_rect = QRectF()            # the slider track in the panel (empty when collapsed)
        self.fade = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade.finished.connect(self._fade_done)

        self.anim = QVariantAnimation(self)
        self.anim.valueChanged.connect(self._on_anim)
        self._hover_timer = QTimer(self, singleShot=True, interval=120, timeout=lambda: self._animate_to(1))
        self._leave_timer = QTimer(self, singleShot=True, interval=380, timeout=lambda: self._animate_to(0))
        self.frame = QTimer(self, interval=33, timeout=self._frame)
        self.slow = QTimer(self, interval=500, timeout=self._slow_tick)

        app = QGuiApplication.instance()
        app.screenAdded.connect(lambda *_: QTimer.singleShot(300, self._place))
        app.screenRemoved.connect(lambda *_: QTimer.singleShot(300, self._place))
        app.primaryScreenChanged.connect(lambda *_: QTimer.singleShot(300, self._place))
        hints = app.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(lambda *_: self._refresh_colors())

    # ------------------------------------------------------------- lifecycle
    def start(self, show: bool = True):
        self._place()
        self._update_mask()
        self.frame.start()
        self.slow.start()
        self._enabled = show                       # False for --snapshot: never put a window on screen
        if show:
            self._frame()
            self._update_visibility()              # auto-hide: stays hidden until something plays

    def _is_playing(self) -> bool:
        """A player says it's playing, or music is coming out of an app that has no media controls."""
        pl = self.player
        if pl is not None and pl.status == "Playing":
            return True
        return self.viz.active and self.det.label in ("MUSIC", "MIXED")

    def _update_visibility(self):
        if not getattr(self, "_enabled", False):
            return
        now = time.monotonic()
        if self._is_playing():
            self._last_play = now
        want = not self.cfg["hide_when_idle"] or now - self._last_play < HIDE_AFTER
        if self._shown and not want and (self.underMouse() or self._menu_open or self.progress > 0.01):
            want = True                            # never vanish from under the pointer
        ghost = False
        if self.cfg["hidden"]:                     # "Hide Ray": invisible, but hovering its spot shows it
            peek = self.underMouse() or self._menu_open or self._vol_drag or self.progress > 0.01
            ghost = self._peek_block or not peek
        if want != self._shown or (want and ghost != self._ghost):
            self._set_shown(want, ghost)

    def _set_shown(self, on: bool, ghost: bool = False):
        self._shown, self._ghost = on, ghost
        self.fade.stop()
        if on:
            if not self.isVisible():
                self._place()
                self.anim.stop()
                self.progress, self._target = 0.0, 0
                self._update_mask()
                self.setWindowOpacity(0.0)
                if QGuiApplication.platformName() == "xcb":
                    _x11_premap(int(self.winId()))  # winId() creates the (still hidden) window; a re-map
                self.show()                         # needs it again, the WM drops states on withdraw
                for ms in (800, 3000):              # backup, once the window manager has it
                    QTimer.singleShot(ms, self._platform_tweaks)
            self.fade.setDuration(160 if not ghost else 420)
            self.fade.setEasingCurve(QEasingCurve(QEasingCurve.Type.OutCubic if not ghost
                                                  else QEasingCurve.Type.InOutCubic))
            self.fade.setStartValue(self.windowOpacity())
            self.fade.setEndValue(0.0 if ghost else 1.0)  # a ghost stays mapped (opacity 0) to feel the hover
        else:
            self._hover_timer.stop()
            self._leave_timer.stop()
            self.fade.setDuration(420)
            self.fade.setEasingCurve(QEasingCurve(QEasingCurve.Type.InOutCubic))
            self.fade.setStartValue(self.windowOpacity())
            self.fade.setEndValue(0.0)
        self.fade.start()

    def remote(self, word: str):
        """Commands from a second launch of Ray: show | hide | toggle."""
        if word == "toggle":
            word = "show" if self.cfg["hidden"] or not self._shown else "hide"
        if word == "hide":
            self._set_hidden(True)
        elif word == "show":
            self._last_play = time.monotonic() + SHOW_FOR - HIDE_AFTER    # stay up a moment even if idle
            self._set_hidden(False)

    def _set_hidden(self, on: bool):
        self.cfg["hidden"] = bool(on)
        self.cfg.save()
        self._peek_block = bool(on)
        if on:
            self._leave_timer.stop()
            self._animate_to(0)
            QToolTip.hideText()
        self._update_visibility()

    def _fade_done(self):
        if not self._shown and self.isVisible():
            QToolTip.hideText()
            self.hide()

    def _platform_tweaks(self):
        plat = QGuiApplication.platformName()
        if plat == "xcb":
            _x11_sticky(int(self.winId()))
        elif plat == "cocoa":
            _mac_tweaks(int(self.winId()))

    def snapshot(self, path: str, expanded: bool):
        """Render the island (collapsed or popped out) to a PNG; used for screenshots/tests."""
        self.anim.stop()
        self.progress = 1.0 if expanded else 0.0
        self._target = int(expanded)
        self._frame()
        pm = self.grab()
        r = self._pill_rect().toAlignedRect().adjusted(-2, 0, 2, 2).intersected(QRect(0, 0, EW, EH))
        dpr = pm.devicePixelRatio()
        crop = pm.copy(QRect(int(r.x() * dpr), int(r.y() * dpr), int(r.width() * dpr), int(r.height() * dpr)))
        return crop.save(path)

    # -------------------------------------------------------------- geometry
    def _screen(self):
        name = self.cfg.get("screen") or ""
        for s in QGuiApplication.screens():
            if s.name() == name:
                return s
        return QGuiApplication.primaryScreen()

    def _place(self):
        g = self._screen().availableGeometry()
        self._screen_geo = QRect(g)
        self.setGeometry(g.x() + (g.width() - EW) // 2, g.y(), EW, EH)

    def _pill_rect(self) -> QRectF:
        t = self.progress
        w, h = _lerp(CW, EW, t), _lerp(CH, EH, t)
        return QRectF((EW - w) / 2, 0, w, h)

    def _update_mask(self):
        # clicks outside the pill fall through to the windows underneath
        self.setMask(QRegion(self._pill_rect().toAlignedRect().adjusted(-1, 0, 1, 1)))

    # ------------------------------------------------------------- animation
    def _animate_to(self, target: int):
        if target == 0 and self._menu_open:
            return
        if self._target == target and (self.anim.state() == QVariantAnimation.State.Running
                                       or self.progress == float(target)):
            return
        self._target = target
        self.anim.stop()
        self.anim.setStartValue(float(self.progress))
        self.anim.setEndValue(float(target))
        self.anim.setDuration(int(60 + 260 * abs(target - self.progress)))
        self.anim.setEasingCurve(QEasingCurve(QEasingCurve.Type.OutCubic if target
                                              else QEasingCurve.Type.InOutCubic))
        self.anim.start()
        self.frame.setInterval(16)
        if target == 0:
            self._hover_btn = ""
            QToolTip.hideText()

    def _on_anim(self, v):
        self.progress = float(v)
        self._update_mask()
        self.update()

    # ----------------------------------------------------------------- ticks
    def _frame(self):
        self.viz.update()
        self.det = self.engine.detector.state
        self.player = self.engine.current_player()
        self.update()
        busy = self.anim.state() == QVariantAnimation.State.Running or self.progress > 0.01
        want = 16 if busy else (33 if self.viz.active else 200)
        if self.frame.interval() != want:
            self.frame.setInterval(want)

    def _slow_tick(self):
        self.engine.tick()
        self._update_visibility()
        vol = self.engine.volume
        watch = self.progress > 0.01 or time.monotonic() - self._vol_flash < 3.0
        if watch and not vol.watching:
            vol.refresh()
        vol.watching = watch
        if self._screen().availableGeometry() != self._screen_geo:
            self._place()

    # ----------------------------------------------------------------- mouse
    def enterEvent(self, e):
        self._leave_timer.stop()
        if self._ghost and not self._peek_block:
            QTimer.singleShot(0, self._update_visibility)     # peek: fade the hidden pill in
        if self._target == 0:
            self._hover_timer.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover_timer.stop()
        self._peek_block = False
        if not self._menu_open:
            self._leave_timer.start()
        super().leaveEvent(e)

    def mouseMoveEvent(self, e):
        if self._vol_drag:
            self._vol_from_x(e.position().x())
            return
        name = self._hit(e.position())
        if name != self._hover_btn:
            self._hover_btn = name
            self.update()
            if name:
                QToolTip.showText(e.globalPosition().toPoint(), self._tooltip(name), self)
            else:
                QToolTip.hideText()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            self._open_menu(e.globalPosition().toPoint())
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self.progress < 0.6:
            return                                   # the panel pops out on hover only, not on click
        if self._vol_hit(e.position()):
            self._vol_drag = True
            self._vol_from_x(e.position().x())
            return
        name = self._hit(e.position())
        if name:
            self._click(name)

    def mouseReleaseEvent(self, e):
        if self._vol_drag:
            self._vol_drag = False
            self.update()

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        vol = self.engine.volume
        if not d or vol.level is None:
            vol.refresh()
            return
        notches = d / 120.0
        vol.set_level(round((vol.level + VOL_STEP * notches) / 0.01) * 0.01)
        self._vol_flash = time.monotonic()
        vol.watching = True
        if self._hover_btn == "mute" or self.progress < 0.6:
            QToolTip.hideText()
        self.update()
        e.accept()

    def _vol_hit(self, pos: QPointF) -> bool:
        r = self._vol_rect
        return (self.progress >= 0.6 and not r.isEmpty() and self.engine.volume.available
                and r.adjusted(-6, -9, 6, 9).contains(pos))

    def _vol_from_x(self, x: float):
        r = self._vol_rect
        if r.width() > 0:
            self.engine.volume.set_level(_clamp((x - r.left()) / r.width()))
            self.update()

    def _hit(self, pos: QPointF) -> str:
        if self.progress < 0.6:
            return ""
        for name, (c, r) in self._btns.items():
            if (pos.x() - c.x()) ** 2 + (pos.y() - c.y()) ** 2 <= (r + 5) ** 2:
                return name
        return ""

    def _click(self, name: str):
        pl = self.player
        players = self.engine.players
        if name == "prev":
            players.command(pl, "previous")
        elif name == "play":
            players.command(pl, "play-pause")
            if pl:
                pl.status = "Paused" if pl.status == "Playing" else "Playing"     # instant feedback
        elif name == "next":
            players.command(pl, "next")
        elif name == "repeat":
            if pl and pl.loop:
                cur = pl.loop if pl.loop in LOOP_CYCLE else "None"
                nxt = LOOP_CYCLE[(LOOP_CYCLE.index(cur) + 1) % len(LOOP_CYCLE)]
                players.set_loop(pl, nxt)
                pl.loop = nxt
        elif name == "style":
            self._set_style(self._next_style())
            QToolTip.showText(QCursor.pos(), self._tooltip("style"), self)
        elif name == "mute":
            vol = self.engine.volume
            if vol.available:
                vol.set_muted(not vol.muted)
                QToolTip.showText(QCursor.pos(), self._tooltip("mute"), self)
        elif name == "gear":
            c, r = self._btns["gear"]
            self._open_menu(self.mapToGlobal(QPoint(int(c.x() - r), int(c.y() + r + 6))))
        self.update()

    def _tooltip(self, name: str) -> str:
        if name == "repeat":
            pl = self.player
            if not pl or not pl.loop:
                return "Repeat (this player doesn't support it)"
            return "Repeat: " + {"None": "off", "Track": "this song", "Playlist": "playlist"}.get(pl.loop, pl.loop)
        if name == "style":
            names = dict(STYLES)
            return f"Look: {names.get(self.cfg['style'], '?')}  →  click for {names[self._next_style()]}"
        if name == "mute":
            vol = self.engine.volume
            if not vol.available:
                return "Volume: " + (vol.status or "not available")
            pct = f"{round(vol.level * 100)}%"
            return f"Muted ({pct}): click to unmute" if vol.muted else f"Volume {pct}: click to mute, scroll to change"
        return {"prev": "Previous", "play": "Play / pause", "next": "Next", "gear": "Settings"}.get(name, "")

    # -------------------------------------------------------------- settings
    def _open_menu(self, gpos: QPoint):
        c = self.colors
        m = QMenu(self)
        if not c.native_menu:
            m.setStyleSheet(menu_stylesheet(c))
        head = m.addAction("Ray · Settings")
        head.setEnabled(False)
        m.addSeparator()

        sub = m.addMenu("Colors")
        grp = QActionGroup(sub)
        for key, label in COLOR_MODES:
            a = sub.addAction(label)
            a.setCheckable(True)
            a.setChecked(self.cfg["colors"] == key)
            grp.addAction(a)
            a.triggered.connect(lambda _=False, k=key: self._set_colors(k))

        sub = m.addMenu("Look")
        grp2 = QActionGroup(sub)
        for key, label in STYLES:
            a = sub.addAction(label)
            a.setCheckable(True)
            a.setChecked(self.cfg["style"] == key)
            grp2.addAction(a)
            a.triggered.connect(lambda _=False, k=key: self._set_style(k))

        screens = QGuiApplication.screens()
        if len(screens) > 1:
            sub = m.addMenu("Show on screen")
            grp3 = QActionGroup(sub)
            current, primary = self._screen(), QGuiApplication.primaryScreen()
            for s in screens:
                g = s.geometry()
                label = f"{s.name()}  ({g.width()}×{g.height()})" + ("  · main" if s == primary else "")
                a = sub.addAction(label)
                a.setCheckable(True)
                a.setChecked(s == current)
                grp3.addAction(a)
                a.triggered.connect(lambda _=False, n=s.name(): self._set_screen(n))

        m.addSeparator()
        art = m.addAction("Download cover art (uses the internet)")
        art.setCheckable(True)
        art.setChecked(bool(self.cfg["cover_art"]))
        art.toggled.connect(self._set_cover_art)
        idle = m.addAction("Hide when nothing is playing")
        idle.setCheckable(True)
        idle.setChecked(bool(self.cfg["hide_when_idle"]))
        idle.toggled.connect(self._set_hide_when_idle)
        auto = m.addAction("Start Ray when I log in")
        auto.setCheckable(True)
        auto.setChecked(autostart_enabled())
        auto.toggled.connect(self._set_autostart)

        hide = m.addAction("Hide Ray (hover its spot to peek)")
        hide.setCheckable(True)
        hide.setChecked(bool(self.cfg["hidden"]))
        hide.toggled.connect(self._set_hidden)

        m.addSeparator()
        for line in self.engine.status_lines():
            a = m.addAction(line)
            a.setEnabled(False)
        m.addSeparator()
        m.addAction("Quit Ray").triggered.connect(QGuiApplication.instance().quit)

        self._menu_open = True
        self._leave_timer.stop()
        m.exec(gpos)
        self._menu_open = False
        if self._peek_block:                     # just picked "Hide Ray": tuck in and vanish now
            self._animate_to(0)
            self._update_visibility()
        elif not self.underMouse():
            self._leave_timer.start()

    def _set_colors(self, key: str):
        self.cfg["colors"] = key
        self.cfg.save()
        self._refresh_colors()

    def _refresh_colors(self):
        self.colors = make_colors(self.cfg["colors"])
        self.update()

    def _set_style(self, key: str):
        self.cfg["style"] = key
        self.cfg.save()
        self.update()

    def _next_style(self) -> str:
        keys = [k for k, _ in STYLES]
        cur = self.cfg["style"] if self.cfg["style"] in keys else keys[0]
        return keys[(keys.index(cur) + 1) % len(keys)]

    def _set_screen(self, name: str):
        self.cfg["screen"] = name
        self.cfg.save()
        self._place()

    def _set_cover_art(self, on: bool):
        self.cfg["cover_art"] = bool(on)
        self.cfg.save()
        self._art.clear()
        self._art_scaled.clear()

    def _set_hide_when_idle(self, on: bool):
        self.cfg["hide_when_idle"] = bool(on)
        self.cfg.save()
        self._update_visibility()

    def _set_autostart(self, on: bool):
        try:
            set_autostart(on, self.script, self.icon)
        except OSError as e:
            QToolTip.showText(QCursor.pos(), f"Couldn't change autostart: {e}", self)

    def event(self, e):
        kinds = {QEvent.Type.ApplicationPaletteChange, QEvent.Type.PaletteChange}
        theme_change = getattr(QEvent.Type, "ThemeChange", None)
        if theme_change is not None:
            kinds.add(theme_change)
        if e.type() in kinds and self.cfg["colors"] == "system":
            QTimer.singleShot(0, self._refresh_colors)
        return super().event(e)

    # -------------------------------------------------------------- painting
    def _font(self, px: int, bold: bool = False, spacing: float = 0.0) -> QFont:
        f = QFont(self.font())
        f.setPixelSize(px)
        f.setBold(bold)
        if spacing:
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
        return f

    def _state_color(self, label: str) -> QColor:
        c = self.colors
        return {"MUSIC": c.c1, "MIXED": c.c2, "TALK": c.talk, "SOUND": c.sound}.get(label, c.quiet)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        c = self.colors
        r = self._pill_rect()
        t = self.progress
        rad = _lerp(14, 22, t)
        p.fillPath(_pill_path(r, rad), c.bg)
        p.setPen(QPen(c.edge, 1.0))
        p.setBrush(NO_BRUSH)
        p.drawPath(_edge_path(r.adjusted(0.5, 0, -0.5, -0.5), rad))
        ca = _clamp(1 - t * 2.4)
        ea = _clamp((t - 0.42) / 0.58)
        if ca > 0:
            self._paint_collapsed(p, r, ca)
        if ea > 0:
            self._paint_expanded(p, r, ea)
        else:
            self._btns = {}
        p.end()

    def _paint_collapsed(self, p: QPainter, r: QRectF, a: float):
        c, d = self.colors, self.det
        col = self._state_color(d.label)
        quiet = d.label == "QUIET"
        cy = CH / 2
        x = r.left() + 15
        p.setPen(NO_PEN)
        if not quiet:
            p.setBrush(_fade(col, 0.25 * a))
            p.drawEllipse(QPointF(x, cy), 6.5, 6.5)
        p.setBrush(_fade(col, a))
        p.drawEllipse(QPointF(x, cy), 3.5, 3.5)
        # just the song title + the waveform in the current look (no MUSIC/TALK words here)
        vr = QRectF(r.right() - 126, 7, 112, CH - 14)
        title, playing = self._pill_text()
        vol = self.engine.volume
        if time.monotonic() - self._vol_flash < VOL_SHOW and vol.level is not None:
            title, playing = ("Muted" if vol.muted else f"Volume {round(vol.level * 100)}%"), True
        f = self._font(12, True)
        p.setFont(f)
        p.setPen(_fade(c.text if playing else c.text2, a))
        tx = x + 12
        p.drawText(QPointF(tx, cy + QFontMetricsF(f).capHeight() / 2),
                   QFontMetricsF(f).elidedText(title, ELIDE, vr.left() - 12 - tx))
        paint_viz(p, vr, self.viz, self.cfg["style"], c.c1, c.c2, 16, a * (0.45 if quiet else 1.0), c.head)

    def _pill_text(self) -> tuple[str, bool]:
        """Text for the small pill: the song title when there is one. -> (text, playing?)"""
        pl = self.player
        if pl and pl.title:
            return pl.title, pl.status == "Playing" or self.viz.active
        if self.viz.active:
            return self.engine.source_name() or "Listening…", True
        if pl:
            return pl.pretty, False
        return "Nothing playing", False

    def _paint_expanded(self, p: QPainter, r: QRectF, a: float):
        c, d, pl = self.colors, self.det, self.player
        pad = 18
        L, R, top = r.left() + pad, r.right() - pad, r.top()
        col = self._state_color(d.label)
        quiet = d.label == "QUIET"

        # header: where the sound comes from + the music/talk badge
        fb = self._font(10, True, 1.0)
        fmb = QFontMetricsF(fb)
        badge = self._badge_text()
        bw, bh = fmb.horizontalAdvance(badge) + 28, 20.0
        brect = QRectF(R - bw, top + 11, bw, bh)
        fh = self._font(10, True, 1.6)
        p.setFont(fh)
        p.setPen(_fade(c.text2, a))
        src = (self.engine.source_name() or "Ray").upper()
        if pl and pl.status == "Paused" and not self.viz.active:
            src += "  ·  PAUSED"
        p.drawText(QPointF(L, top + 25), QFontMetricsF(fh).elidedText(src, ELIDE, brect.left() - L - 10))
        p.setPen(NO_PEN)
        p.setBrush(_fade(col, 0.16 * a))
        p.drawRoundedRect(brect, bh / 2, bh / 2)
        p.setBrush(_fade(col, a))
        p.drawEllipse(QPointF(brect.left() + 11, brect.center().y()), 3.2, 3.2)
        p.setFont(fb)
        p.setPen(_fade(c.text2 if quiet else col, a))
        p.drawText(QPointF(brect.left() + 20, brect.center().y() + fmb.capHeight() / 2), badge)

        # cover + title / artist / what the detector hears
        art_r = QRectF(L, top + 42, 58, 58)
        self._paint_art(p, art_r, pl, a)
        tx = art_r.right() + 12
        tw = R - tx
        title, artist = self._titles()
        ft = self._font(15, True)
        p.setFont(ft)
        p.setPen(_fade(c.text, a))
        p.drawText(QPointF(tx, top + 62), QFontMetricsF(ft).elidedText(title, ELIDE, tw))
        fa = self._font(12)
        p.setFont(fa)
        p.setPen(_fade(c.text2, a))
        p.drawText(QPointF(tx, top + 80), QFontMetricsF(fa).elidedText(artist, ELIDE, tw))
        fd = self._font(10, True, 0.5)
        p.setFont(fd)
        p.setPen(_fade(c.text2 if quiet else col, a * 0.95))
        p.drawText(QPointF(tx, top + 97), QFontMetricsF(fd).elidedText(self._detail_text(), ELIDE, tw))

        # the big visualizer
        vr = QRectF(L, top + 112, R - L, 46)
        paint_viz(p, vr, self.viz, self.cfg["style"], c.c1, c.c2, 36, a * (0.5 if quiet else 1.0), c.head)

        # controls: settings ... previous, play/pause, next, repeat, look
        cy, cx = top + 187, r.center().x()
        btns = {"gear": (QPointF(L + 10, cy), 10.0), "prev": (QPointF(cx - 58, cy), 13.0),
                "play": (QPointF(cx, cy), 19.0), "next": (QPointF(cx + 58, cy), 13.0),
                "repeat": (QPointF(cx + 106, cy), 12.0), "style": (QPointF(cx + 142, cy), 8.0)}
        vol = self.engine.volume
        btns["mute"] = (QPointF(L + 46, cy), 10.0)
        track = QRectF(L + 64, cy - 2, (cx - 58 - 13 - 14) - (L + 64), 4)
        self._vol_rect = track if a > 0.6 else QRectF()
        self._paint_volume(p, track, a)
        self._btns = btns if a > 0.6 else {}
        for name, (pt, rad) in btns.items():
            hov = name == self._hover_btn
            enabled = pl is not None or name in ("gear", "style")
            if name == "mute":
                enabled = vol.available
            if name == "repeat" and not (pl and pl.loop):
                enabled = False
            al = a * (1.0 if enabled else 0.3)
            if hov and enabled and name != "play":
                p.setPen(NO_PEN)
                p.setBrush(_fade(c.text, 0.10 * a))
                p.drawEllipse(pt, rad + 5, rad + 5)
            if name == "play":
                p.setPen(NO_PEN)
                p.setBrush(_fade(c.c1, al * (0.85 if hov else 1.0)))
                p.drawEllipse(pt, rad, rad)
                playing = pl is not None and pl.status == "Playing"
                (_icon_pause if playing else _icon_play)(p, pt, 7.5, _fade(c.on_c1, al))
            elif name in ("prev", "next"):
                _icon_skip(p, pt, 6.5, _fade(c.text, al), back=(name == "prev"))
            elif name == "repeat":
                mode = pl.loop if pl else ""
                on = mode in ("Playlist", "Track")
                _icon_repeat(p, pt, 7.0, _fade(c.c1 if on else c.text2, al), mode == "Track",
                             self._font(8, True))
                if on:
                    p.setPen(NO_PEN)
                    p.setBrush(_fade(c.c1, al))
                    p.drawEllipse(QPointF(pt.x(), pt.y() + 12), 1.6, 1.6)
            elif name == "style":
                _icon_style(p, pt, rad, _fade(c.c1, al), _fade(c.c2, al), _fade(c.text, al * 0.5))
            elif name == "gear":
                _icon_gear(p, pt, 7.5, _fade(c.text if hov else c.text2, al))
            elif name == "mute":
                _icon_speaker(p, pt, 7.0, _fade(c.text if hov else c.text2, al),
                              vol.level or 0.0, vol.muted or not vol.level)

    def _paint_volume(self, p: QPainter, track: QRectF, a: float):
        c, vol = self.colors, self.engine.volume
        on = vol.available
        lvl = _clamp(vol.level or 0.0)
        p.setPen(NO_PEN)
        p.setBrush(_fade(c.text, 0.16 * a * (1 if on else 0.5)))
        p.drawRoundedRect(track, 2, 2)
        if not on:
            return
        fill = QRectF(track.left(), track.top(), track.width() * lvl, track.height())
        p.setBrush(_fade(c.text2 if vol.muted else c.c1, a))
        p.drawRoundedRect(fill, 2, 2)
        knob = 6.5 if (self._vol_drag or self._vol_hit(QPointF(self.mapFromGlobal(QCursor.pos())))) else 5.0
        p.setBrush(_fade((c.head or c.text) if not vol.muted else c.text2, a))
        p.drawEllipse(QPointF(fill.right(), track.center().y()), knob, knob)

    def _paint_art(self, p: QPainter, rect: QRectF, pl: Player | None, a: float):
        c = self.colors
        clip = QPainterPath()
        clip.addRoundedRect(rect, 10, 10)
        pm = self._art_for(pl) if pl else None
        p.save()
        p.setClipPath(clip)
        if pm is not None:
            key = pl.art_url
            dpr = self.devicePixelRatioF()
            size = QRect(0, 0, int(rect.width() * dpr), int(rect.height() * dpr)).size()
            scaled = self._art_scaled.get(key)
            if scaled is None or scaled.width() < size.width():
                scaled = pm.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                   Qt.TransformationMode.SmoothTransformation)
                self._art_scaled[key] = scaled
            src = QRectF((scaled.width() - size.width()) / 2, (scaled.height() - size.height()) / 2,
                         size.width(), size.height())
            p.setOpacity(a)
            p.drawPixmap(rect, scaled, src)
            p.setOpacity(1.0)
        else:
            g = QLinearGradient(rect.topLeft(), rect.bottomRight())
            g.setColorAt(0.0, _fade(c.c1, 0.30 * a))
            g.setColorAt(1.0, _fade(c.c2, 0.10 * a))
            p.fillPath(clip, QBrush(g))
            p.setPen(NO_PEN)
            p.setBrush(_fade(c.text, 0.85 * a))
            heights, bw, gap = (0.35, 0.7, 1.0, 0.55, 0.8), 4.0, 3.0
            x0 = rect.center().x() - (5 * bw + 4 * gap) / 2
            for i, hh in enumerate(heights):
                h = 20 * hh
                p.drawRoundedRect(QRectF(x0 + i * (bw + gap), rect.center().y() - h / 2, bw, h), 2, 2)
        p.restore()
        p.setPen(QPen(_fade(c.text, 0.12 * a), 1))
        p.setBrush(NO_BRUSH)
        p.drawPath(clip)

    # ---------------------------------------------------------------- texts
    def _badge_text(self) -> str:
        return LABELS.get(self.det.label, self.det.label)

    def _detail_text(self) -> str:
        """What Ray hears, in words only (no scores)."""
        d = self.det
        if d.label == "QUIET":
            return self.engine.capture.status or "Silence"
        if d.label == "MUSIC":
            if d.detail:
                return d.detail if "music" in d.detail.lower() else f"Music  ·  {d.detail}"
            return "Music"
        if d.label == "MIXED":
            return "Music + talk"
        if d.label == "TALK":
            return "Talk"
        return d.detail or "Other sound"

    def _titles(self) -> tuple[str, str]:
        pl = self.player
        if pl and pl.title:
            return pl.title, pl.artist or pl.album or pl.pretty
        if self.viz.active:
            return "Listening…", self.engine.source_name() or "System audio"
        if pl:
            return pl.pretty, pl.status
        return "Nothing playing", "Play something to see it here"

    # ------------------------------------------------------------- cover art
    def _art_for(self, pl: Player) -> QPixmap | None:
        url = (pl.art_url or "").strip()
        if not url:
            return None
        if url in self._art:
            return self._art[url]
        if url.startswith("file://"):
            pm = QPixmap(QUrl(url).toLocalFile())
            self._art[url] = None if pm.isNull() else pm
        elif url.startswith("https://") and self.cfg["cover_art"] and url not in self._art_pending:
            self._art_pending.add(url)
            reply = self._nam.get(QNetworkRequest(QUrl(url)))
            reply.finished.connect(lambda r=reply, u=url: self._art_done(u, r))
            return None
        else:
            return None
        while len(self._art) > 40:
            self._art.pop(next(iter(self._art)))
        return self._art[url]

    def _art_done(self, url: str, reply: QNetworkReply):
        self._art_pending.discard(url)
        pm = QPixmap()
        if reply.error() == QNetworkReply.NetworkError.NoError:
            pm.loadFromData(bytes(reply.read(8_000_000)))
        self._art[url] = None if pm.isNull() else pm
        reply.deleteLater()
        self.update()
