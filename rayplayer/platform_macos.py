"""macOS backend (experimental): loopback-device capture + Spotify / Apple Music via AppleScript.

macOS does not let apps record system audio directly. Ray listens to a free
loopback driver instead (BlackHole, Loopback, Soundflower, Background Music);
see the README for the 2-minute setup. Needs:  pip install soundcard
Not yet verified on real Mac hardware.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .audio import CHUNK, SAMPLE_RATE, ThreadedCapture
from .players import MediaWatcher, Player

LOOPBACK_HINTS = ("blackhole", "loopback", "soundflower", "background music", "ishowu")


class DeviceCapture(ThreadedCapture):
    name = "macOS (loopback device)"

    def capture_until_stopped(self):
        try:
            import soundcard as sc
        except ImportError:
            self.status = "pip install soundcard"
            self._stop.wait(30.0)
            return
        mics = sc.all_microphones(include_loopback=True)
        mic = next((m for m in mics if any(h in m.name.lower() for h in LOOPBACK_HINTS)), None)
        if mic is None:
            self.status = "Install the free BlackHole driver to let Ray hear system audio (see README)"
            self._stop.wait(10.0)
            return
        self.name = f"macOS ({mic.name})"
        with mic.recorder(samplerate=SAMPLE_RATE, channels=1, blocksize=CHUNK) as rec:
            while not self._stop.is_set():
                data = rec.record(numframes=CHUNK)
                self.push(data[:, 0] if data.ndim > 1 else data)


# Each script first checks the app is running, so polling never launches it.
_SPOTIFY = '''
if application "Spotify" is running then
	tell application "Spotify"
		if player state is stopped then return "stopped"
		set t to current track
		return (player state as string) & tab & (artist of t) & tab & (name of t) & tab & (album of t) & tab & (repeating as string) & tab & (artwork url of t)
	end tell
end if
return ""
'''

_MUSIC = '''
if application "Music" is running then
	tell application "Music"
		if player state is stopped then return "stopped"
		set t to current track
		return (player state as string) & tab & (artist of t) & tab & (name of t) & tab & (album of t) & tab & (song repeat as string) & tab & ""
	end tell
end if
return ""
'''

_APPS = {
    "spotify": ("Spotify", _SPOTIFY,
                [Path("/Applications/Spotify.app"), Path.home() / "Applications/Spotify.app"]),
    "music": ("Music", _MUSIC,
              [Path("/System/Applications/Music.app"), Path("/Applications/Music.app")]),
}


def _osascript(script: str) -> str:
    r = subprocess.run(["osascript"], input=script, capture_output=True, text=True, timeout=4)
    return r.stdout.strip()


class AppleScriptWatcher(MediaWatcher):
    backend = "AppleScript (Spotify, Apple Music)"

    def __init__(self):
        super().__init__(interval=1.5)
        self._installed = {k: any(p.exists() for p in v[2]) for k, v in _APPS.items()}

    def poll(self) -> list[Player]:
        players = []
        for key, (app, script, _) in _APPS.items():
            if not self._installed.get(key):
                continue
            out = _osascript(script)
            if not out:
                continue
            parts = out.split("\t")
            state = parts[0].strip().lower()
            status = {"playing": "Playing", "paused": "Paused"}.get(state, "Stopped")
            if len(parts) < 6:
                players.append(Player(key, key, status, loop=""))
                continue
            _, artist, title, album, rep, art = parts[:6]
            if key == "spotify":
                loop = "Playlist" if rep.strip() == "true" else "None"
            else:
                loop = {"off": "None", "one": "Track", "all": "Playlist"}.get(rep.strip(), "")
            players.append(Player(key, key, status, artist, title, album, loop, art.strip()))
        return players

    def do_command(self, player: Player, action: str):
        app = _APPS[player.instance][0]
        verb = {"previous": "previous track", "next": "next track", "play-pause": "playpause"}[action]
        _osascript(f'tell application "{app}" to {verb}')

    def do_set_loop(self, player: Player, mode: str):
        if player.instance == "spotify":
            # Spotify only has repeat on/off: Playlist = on, anything else = off
            on = "true" if mode == "Playlist" else "false"
            _osascript(f'tell application "Spotify" to set repeating to {on}')
        else:
            value = {"None": "off", "Track": "one", "Playlist": "all"}[mode]
            _osascript(f'tell application "Music" to set song repeat to {value}')
