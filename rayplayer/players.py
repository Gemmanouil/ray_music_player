"""Media players (now playing info + controls), platform independent part."""
from __future__ import annotations

import queue
import threading
from dataclasses import dataclass

LOOP_CYCLE = ["None", "Playlist", "Track"]       # what the repeat button steps through

# substring of the player/app id (lowercase) -> nice name
_PRETTY = [
    ("spotify", "Spotify"), ("firefox", "Firefox"), ("308046b0af4a39cb", "Firefox"),
    ("msedge", "Edge"), ("edge", "Edge"), ("chromium", "Chromium"), ("chrome", "Chrome"),
    ("brave", "Brave"), ("opera", "Opera"), ("vivaldi", "Vivaldi"), ("vlc", "VLC"),
    ("mpv", "mpv"), ("kdeconnect", "Phone (KDE Connect)"), ("plasma-browser-integration", "Browser"),
    ("elisa", "Elisa"), ("rhythmbox", "Rhythmbox"), ("haruna", "Haruna"), ("audacious", "Audacious"),
    ("strawberry", "Strawberry"), ("zunemusic", "Media Player"),
]
_EXACT = {"music": "Apple Music", "ray-demo": "Ray demo"}


def pretty_name(raw: str) -> str:
    low = raw.lower()
    if low in _EXACT:
        return _EXACT[low]
    for key, nice in _PRETTY:
        if key in low:
            return nice
    base = raw.split(".")[0]
    return base[:1].upper() + base[1:] if base else "Player"


@dataclass
class Player:
    name: str                   # backend id (playerctl name, Windows app id, "spotify"...)
    instance: str               # what the backend needs to address this exact player
    status: str                 # Playing | Paused | Stopped
    artist: str = ""
    title: str = ""
    album: str = ""
    loop: str = ""              # "" = repeat not supported, else None | Track | Playlist
    art_url: str = ""

    @property
    def pretty(self) -> str:
        return pretty_name(self.name)

    def matches_app(self, app: dict) -> bool:
        hay = f"{app.get('name', '')} {app.get('binary', '')}".lower()
        n = self.name.lower().split(".")[0]
        return bool(n) and (n in hay or (n == "chrome" and "chrom" in hay))


class MediaWatcher(threading.Thread):
    """Base: polls the platform for players; commands run on this same thread."""

    backend = "none"

    def __init__(self, interval: float = 1.0):
        super().__init__(daemon=True, name="ray-media")
        self.interval = interval
        self._lock = threading.Lock()
        self._players: list[Player] = []
        self._wake = threading.Event()
        self._cmds: queue.SimpleQueue = queue.SimpleQueue()
        self.last_playing = ""
        self.status = ""

    @property
    def players(self) -> list[Player]:
        with self._lock:
            return list(self._players)

    def run(self):
        self.setup()
        while True:
            self._drain()
            try:
                players = self.poll()
            except Exception as e:
                players, self.status = [], f"{type(e).__name__}: {e}"
            with self._lock:
                self._players = players
            for p in players:
                if p.status == "Playing":
                    self.last_playing = p.instance
            self._wake.wait(self.interval)
            self._wake.clear()

    def _drain(self):
        while True:
            try:
                kind, player, arg = self._cmds.get_nowait()
            except queue.Empty:
                return
            try:
                if kind == "cmd":
                    self.do_command(player, arg)
                else:
                    self.do_set_loop(player, arg)
            except Exception:
                pass

    # -- public API (called from the UI thread)
    def command(self, player: Player | None, action: str):
        """action: previous | play-pause | next"""
        if player is not None:
            self._cmds.put(("cmd", player, action))
            self._wake.set()

    def set_loop(self, player: Player | None, mode: str):
        if player is not None:
            self._cmds.put(("loop", player, mode))
            self._wake.set()

    def current(self, active_apps: list[dict]) -> Player | None:
        players = self.players
        if not players:
            return None

        def rank(p: Player):
            playing = p.status == "Playing"
            audible = any(p.matches_app(a) for a in active_apps)
            return (playing and audible, playing, audible, p.instance == self.last_playing,
                    p.status == "Paused", bool(p.title))
        return max(players, key=rank)

    # -- backend hooks
    def setup(self):
        pass

    def poll(self) -> list[Player]:
        return []

    def do_command(self, player: Player, action: str):
        pass

    def do_set_loop(self, player: Player, mode: str):
        pass
