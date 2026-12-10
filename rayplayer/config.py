"""Settings file + "start at login" for Linux, Windows and macOS."""
from __future__ import annotations

import json
import os
import plistlib
import subprocess
import sys
from pathlib import Path

APP_ID = "ray-music-player"
DEFAULTS = {
    "colors": "mono",        # mono (black & white) | system | goingdark
    "style": "bars",         # bars | wave | scope
    "screen": "",            # screen name; "" = primary screen
    "cover_art": False,      # download cover art from the internet (e.g. Spotify's CDN)
    "hide_when_idle": True,  # no pill at all while nothing is playing; it fades in when music starts
    "hidden": False,         # "Hide Ray": gone even while music plays, until Ray is opened again
}


def config_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "RayMusicPlayer"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "RayMusicPlayer"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP_ID


class Config(dict):
    def __init__(self, path: Path | None = None):
        super().__init__(DEFAULTS)
        self.path = path or config_dir() / "config.json"
        try:
            data = json.loads(self.path.read_text())
            self.update({k: v for k, v in data.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(self), indent=2))
            tmp.replace(self.path)
        except OSError:
            pass


# ------------------------------------------------------------------- autostart
def launch_command(script: Path, *extra: str) -> list[str]:
    exe = Path(sys.executable)
    if sys.platform == "win32" and exe.with_name("pythonw.exe").exists():
        exe = exe.with_name("pythonw.exe")           # no console window
    return [str(exe), str(script), *extra]


def _linux_file() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart" / f"{APP_ID}.desktop"


def _mac_file() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / "io.github.raymusicplayer.plist"


_WIN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_enabled() -> bool:
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _WIN_KEY) as k:
                winreg.QueryValueEx(k, "RayMusicPlayer")
            return True
        except OSError:
            return False
    if sys.platform == "darwin":
        return _mac_file().exists()
    return _linux_file().exists()


def set_autostart(on: bool, script: Path, icon: Path | None = None):
    cmd = launch_command(script, "--autostart")    # a login start keeps Ray hidden if you hid it
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _WIN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, "RayMusicPlayer", 0, winreg.REG_SZ, subprocess.list2cmdline(cmd))
            else:
                try:
                    winreg.DeleteValue(k, "RayMusicPlayer")
                except OSError:
                    pass
        return
    if sys.platform == "darwin":
        f = _mac_file()
        if on:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(plistlib.dumps({"Label": "io.github.raymusicplayer", "ProgramArguments": cmd,
                                          "RunAtLoad": True, "ProcessType": "Interactive"}))
        elif f.exists():
            f.unlink()
        return
    f = _linux_file()
    if on:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(desktop_entry(cmd, icon, comment="Start Ray at login"))
    elif f.exists():
        f.unlink()


def desktop_entry(cmd: list[str], icon: Path | None, comment: str = "") -> str:
    exec_line = " ".join(f'"{c}"' if " " in c else c for c in cmd)
    return ("[Desktop Entry]\nType=Application\nName=Ray Music Player\n"
            f"Comment={comment or 'Live waveform that tells music from talk and silence'}\n"
            f"Exec={exec_line}\n" + (f"Icon={icon}\n" if icon else "") +
            "Terminal=false\nCategories=AudioVideo;Audio;\nStartupNotify=false\n")
