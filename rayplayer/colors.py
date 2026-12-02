"""Color presets.

"mono" (black & white) is the default, "system" follows the OS theme, and
"goingdark" is the exact palette of the Going Dark desktop theme.
"""
from __future__ import annotations

from dataclasses import dataclass

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QGuiApplication, QPalette

# (id, menu label) - "&&" shows a literal "&" in Qt menus
COLOR_MODES = [
    ("mono", "Black && white (default)"),
    ("system", "Match system theme"),
    ("goingdark", "Going Dark (purple && turquoise)"),
]

# Going Dark: the matrix-rain wallpaper fades purple -> turquoise with pale heads on
# black; KDE uses the same purple (active text) and turquoise (focus/links).
GD_PURPLE = QColor(0xA6, 0x4D, 0xFF)        # #a64dff
GD_TURQUOISE = QColor(0x1D, 0xE9, 0xD6)     # #1de9d6
GD_HEAD = QColor(0xE6, 0xFF, 0xFB)          # #e6fffb  bright head of each rain stream
GD_SHADOW = QColor(0x4D, 0x00, 0x8B)        # #4d008b  window-shadow glow
GD_HOVER = QColor(0x5C, 0x9B, 0xEA)         # #5c9bea  KDE hover
GD_INACTIVE = QColor(0x5C, 0x62, 0x6C)      # #5c626c  KDE inactive text


@dataclass
class Colors:
    bg: QColor
    edge: QColor
    text: QColor
    text2: QColor
    c1: QColor              # main accent (music, play button, bars)
    c2: QColor              # second accent (gradients, "music + talk")
    talk: QColor
    sound: QColor
    quiet: QColor
    on_c1: QColor           # icon color drawn on top of c1
    native_menu: bool = False
    head: QColor | None = None   # optional highlight for bar tips / playhead / scope core


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(int(a.red() + (b.red() - a.red()) * t),
                  int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t))


def _a(c: QColor, alpha: float) -> QColor:
    c = QColor(c)
    c.setAlphaF(alpha)
    return c


def system_is_dark(app) -> bool:
    try:
        scheme = app.styleHints().colorScheme()          # Qt >= 6.5
        if scheme == Qt.ColorScheme.Dark:
            return True
        if scheme == Qt.ColorScheme.Light:
            return False
    except AttributeError:
        pass
    return app.palette().color(QPalette.ColorRole.Window).lightness() < 128


def make_colors(mode: str, app=None) -> Colors:
    if mode == "system":
        app = app or QGuiApplication.instance()
        pal = app.palette()
        dark = system_is_dark(app)
        bg = QColor(pal.color(QPalette.ColorRole.Window))
        if dark and bg.lightness() > 128:
            bg = QColor(28, 28, 30)
        elif not dark and bg.lightness() < 128:
            bg = QColor(246, 246, 248)
        text = QColor(pal.color(QPalette.ColorRole.WindowText))
        if abs(text.lightness() - bg.lightness()) < 90:
            text = QColor(240, 240, 240) if dark else QColor(20, 20, 20)
        role = getattr(QPalette.ColorRole, "Accent", QPalette.ColorRole.Highlight)   # Accent: Qt >= 6.6
        acc = QColor(pal.color(role))
        c2 = acc.lighter(140) if dark else acc.darker(135)
        on = QColor(0, 0, 0) if acc.lightness() > 150 else QColor(255, 255, 255)
        return Colors(bg=_a(bg, 1.0), edge=_a(acc, 0.35), text=text, text2=_mix(text, bg, 0.42),
                      c1=acc, c2=c2,
                      talk=QColor(255, 185, 50) if dark else QColor(190, 110, 0),
                      sound=_mix(text, bg, 0.30), quiet=_mix(text, bg, 0.62), on_c1=on,
                      native_menu=True)
    if mode == "goingdark":
        return Colors(bg=QColor(0, 0, 0), edge=GD_SHADOW,
                      text=QColor(255, 255, 255), text2=QColor(150, 150, 160),
                      c1=GD_PURPLE, c2=GD_TURQUOISE,
                      talk=GD_HOVER, sound=GD_HEAD, quiet=GD_INACTIVE,
                      on_c1=QColor(0, 0, 0), head=GD_HEAD)
    # default preset: black & white
    return Colors(bg=QColor(0, 0, 0), edge=QColor(255, 255, 255, 50),
                  text=QColor(255, 255, 255), text2=QColor(160, 160, 160),
                  c1=QColor(255, 255, 255), c2=QColor(150, 150, 150),
                  talk=QColor(220, 220, 220), sound=QColor(170, 170, 170),
                  quiet=QColor(90, 90, 90), on_c1=QColor(0, 0, 0))


def menu_stylesheet(c: Colors) -> str:
    def rgba(q: QColor, a: float | None = None) -> str:
        return f"rgba({q.red()},{q.green()},{q.blue()},{q.alphaF() if a is None else a:.2f})"
    return f"""
    QMenu {{ background: {rgba(c.bg, 1.0)}; color: {rgba(c.text, 1.0)};
             border: 1px solid {rgba(c.edge)}; border-radius: 8px; padding: 6px; }}
    QMenu::item {{ padding: 5px 22px 5px 22px; border-radius: 5px; }}
    QMenu::item:selected {{ background: {rgba(c.c1, 0.22)}; }}
    QMenu::item:disabled {{ color: {rgba(c.text2, 1.0)}; }}
    QMenu::separator {{ height: 1px; background: {rgba(c.text2, 0.3)}; margin: 5px 8px; }}
    QMenu::indicator {{ width: 12px; height: 12px; left: 5px; }}
    """
