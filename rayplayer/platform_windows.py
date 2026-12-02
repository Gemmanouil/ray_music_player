"""Windows backend (experimental): WASAPI loopback capture + system media controls.

Needs:  pip install soundcard winrt-runtime winrt-Windows.Foundation
        winrt-Windows.Media winrt-Windows.Media.Control
Written against the documented soundcard / WinRT APIs; not yet verified on real
Windows hardware. Errors surface in Ray's settings menu instead of crashing.
"""
from __future__ import annotations

import asyncio
import ctypes
import time
import warnings

from .audio import CHUNK, SAMPLE_RATE, ThreadedCapture
from .players import MediaWatcher, Player

# GlobalSystemMediaTransportControlsSessionPlaybackStatus / MediaPlaybackAutoRepeatMode
_STATUS = {3: "Stopped", 4: "Playing", 5: "Paused"}
_REPEAT = {0: "None", 1: "Track", 2: "Playlist"}


class LoopbackCapture(ThreadedCapture):
    """Records what the default speakers play (WASAPI loopback via `soundcard`)."""

    name = "Windows (WASAPI loopback)"

    def capture_until_stopped(self):
        try:
            ctypes.windll.ole32.CoInitializeEx(None, 0)     # COM (MTA) for this thread
        except Exception:
            pass
        try:
            import soundcard as sc
        except ImportError:
            self.status = "pip install soundcard"
            self._stop.wait(30.0)
            return
        warnings.filterwarnings("ignore", module="soundcard")   # "data discontinuity" noise
        speaker = sc.default_speaker()
        mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
        self.name = f"Windows loopback ({speaker.name})"
        last_check = time.monotonic()
        with mic.recorder(samplerate=SAMPLE_RATE, channels=1, blocksize=CHUNK) as rec:
            while not self._stop.is_set():
                data = rec.record(numframes=CHUNK)
                self.push(data[:, 0] if data.ndim > 1 else data)
                if time.monotonic() - last_check > 3.0:       # follow a new default output
                    last_check = time.monotonic()
                    if sc.default_speaker().name != speaker.name:
                        return


async def _wait(op):
    return await op


class WinMediaWatcher(MediaWatcher):
    """Spotify, Edge/Chrome/Firefox, Media Player... via Windows' media transport controls."""

    backend = "Windows media controls"

    def setup(self):
        self._mgr = None
        self._sessions = {}
        self._loop = asyncio.new_event_loop()
        try:
            import winrt.windows.foundation.collections  # noqa: F401  (lets us iterate sessions)
            from winrt.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager as Manager)
        except ImportError:
            self.status = "pip install winrt-Windows.Media.Control (see README)"
            return
        self._mgr = self._loop.run_until_complete(_wait(Manager.request_async()))

    def poll(self) -> list[Player]:
        if self._mgr is None:
            return []
        return self._loop.run_until_complete(self._poll())

    async def _poll(self) -> list[Player]:
        players, sessions = [], {}
        for s in self._mgr.get_sessions():
            app = s.source_app_user_model_id or "?"
            info = s.get_playback_info()
            status = _STATUS.get(int(info.playback_status), "Stopped")
            try:
                props = await s.try_get_media_properties_async()
            except Exception:
                props = None
            mode = info.auto_repeat_mode
            loop = "" if mode is None else _REPEAT.get(int(mode), "")
            players.append(Player(
                name=app, instance=app, status=status,
                artist=(getattr(props, "artist", "") or "") if props else "",
                title=(getattr(props, "title", "") or "") if props else "",
                album=(getattr(props, "album_title", "") or "") if props else "",
                loop=loop))
            sessions[app] = s
        self._sessions = sessions
        return players

    def do_command(self, player: Player, action: str):
        s = self._sessions.get(player.instance)
        if s is None:
            return
        fn = {"previous": s.try_skip_previous_async, "next": s.try_skip_next_async,
              "play-pause": s.try_toggle_play_pause_async}.get(action)
        if fn:
            self._loop.run_until_complete(_wait(fn()))

    def do_set_loop(self, player: Player, mode: str):
        s = self._sessions.get(player.instance)
        if s is None:
            return
        from winrt.windows.media import MediaPlaybackAutoRepeatMode as R
        value = {"None": R.NONE, "Track": R.TRACK, "Playlist": R.LIST}[mode]
        self._loop.run_until_complete(_wait(s.try_change_auto_repeat_mode_async(value)))
