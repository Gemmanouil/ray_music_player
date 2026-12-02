<p align="center">
  <img src="assets/ray.svg" width="96" alt="Ray Music Player icon">
</p>

<h1 align="center">Ray Music Player</h1>

<p align="center">
  A small island at the top of your screen that listens to whatever your computer plays
  (Spotify, a YouTube video, anything) and tells you whether it's <b>music</b>, <b>talk</b> or
  <b>silence</b>, with a live waveform.<br>
  Hover over it and it pops out with the song, player controls and a bigger visualizer.
</p>

<p align="center">
  <img src="assets/screenshots/pill.png" alt="Ray collapsed: a small pill showing the song title and a mini waveform">
</p>

<p align="center">
  <img src="assets/screenshots/bars.png" width="480" alt="Ray popped out: song title, music detection badge, mirrored bars and player controls">
</p>

---

## Features

- **Music, talk or silence.** Ray runs Google's YAMNet sound classifier (521 sound types)
  twice a second on what you hear and labels it `MUSIC`, `TALK`, `MUSIC + TALK`, `SOUND` (games,
  notifications...) or `QUIET`. It even guesses the genre when it's sure.
- **Works on any source**: Spotify, YouTube in the browser, VLC, games, calls...
  If your speakers play it, Ray hears it.
- **Live waveform in three looks**: mirrored bars, a scrolling wave or an oscilloscope.
  Switch with the little ◐ button.
- **Now playing**: which app is playing, title and artist, plus previous / play-pause / next /
  repeat buttons (Spotify, browsers, VLC and anything else that supports media keys).
- **Settings (⚙)**: colors (**Black & white** by default, **Match system theme**, or **Going Dark**:
  purple `#a64dff` fading to turquoise `#1de9d6` with pale `#e6fffb` tips on black, the palette of
  the Going Dark matrix-rain desktop), look, which monitor to sit on, cover art, start at login.
- **Match system theme** follows your OS's light/dark mode and accent color (where the desktop
  shares one: KDE, Windows, macOS; GNOME gives light/dark) and updates live when you change it.
- **Private**: audio is analysed in memory and never stored or sent anywhere.
  Everything runs on your own CPU; no cloud, no GPU, no TensorFlow.
- **Linux, Windows and macOS.**

| Mirrored bars | Scrolling wave | Oscilloscope |
|---|---|---|
| ![bars](assets/screenshots/bars.png) | ![wave](assets/screenshots/wave.png) | ![scope](assets/screenshots/scope.png) |

| Match system theme (here: a light desktop with a blue accent) | Going Dark (purple and turquoise) |
|---|---|
| ![system](assets/screenshots/system.png) | ![going dark](assets/screenshots/goingdark.png) |

## Platform support

| | Status | System audio | Song info and controls |
|---|---|---|---|
| **Linux** | ✅ tested (KDE Plasma 6 on X11, PipeWire) | PipeWire (or PulseAudio) output monitor | MPRIS via `playerctl` |
| **Windows 10/11** | 🧪 experimental, not yet tested on real hardware | WASAPI loopback | Windows media controls |
| **macOS 12+** | 🧪 experimental, not yet tested on real hardware | a loopback driver such as [BlackHole](https://github.com/ExistentialAudio/BlackHole) | Spotify and Apple Music (AppleScript) |

Tried it on Windows or macOS? Please open an issue and say whether it worked.

## Install and run

You need **Python 3.11 or newer** and the files in this repository:

```bash
git clone https://github.com/Gemmanouil/ray_music_player.git
cd ray_music_player
```

### Linux

Install the dependencies with your package manager (this gives the best match with your desktop theme):

```bash
# Debian / Ubuntu / Kali / Mint
sudo apt install python3-pyqt6 python3-numpy python3-xlib playerctl pipewire-bin pulseaudio-utils
# Fedora
sudo dnf install python3-pyqt6 python3-numpy python3-xlib playerctl pipewire-utils pulseaudio-utils
# Arch / Manjaro
sudo pacman -S python-pyqt6 python-numpy python-xlib playerctl pipewire libpulse
```

Then start it, and optionally add it to your app menu:

```bash
python3 ray.py
./install_linux.sh              # adds "Ray Music Player" to the app menu
./install_linux.sh --autostart  # ...and starts it when you log in
```

Other options: `pip install -r requirements.txt` in a virtualenv works too. On Wayland sessions
Ray runs through XWayland automatically, because Wayland doesn't let apps pick their own position.

### Windows

1. Install Python from [python.org](https://www.python.org/downloads/) (tick *Add python.exe to PATH*).
2. In the project folder: `py -m pip install -r requirements.txt`
3. Double-click **`run_windows.bat`** (or run `pyw ray.py`).

### macOS

macOS doesn't let apps listen to system audio directly, so Ray listens to a free loopback driver:

1. Install BlackHole: `brew install blackhole-2ch` (or download it from
   [existential.audio](https://existential.audio/blackhole/)).
2. Open **Audio MIDI Setup**, click **+**, choose **Create Multi-Output Device**, and tick your
   speakers/headphones **and** *BlackHole 2ch*. Pick that Multi-Output Device as your sound output.
3. `python3 -m pip install -r requirements.txt`
4. Double-click **`run_macos.command`** (or run `python3 ray.py`).
5. Allow the **Microphone** prompt (that's how macOS labels the BlackHole input) and the
   **Automation** prompt the first time Ray reads Spotify or Music.

## Using Ray

- **Hover** over the pill to pop it out; move the mouse away and it tucks itself back in.
  You can also click the pill.
- **Right-click** it or press **⚙** for the settings.
- Buttons: **⚙** settings · **⏮ ⏯ ⏭** · **🔁** repeat (off → playlist → this song) · **◐** next look.
- Try it without playing anything: `python3 ray.py --demo` (a built-in synth loop and a fake player).

The small pill shows the song title and the waveform; the popped-out panel shows what Ray hears:

| Label | Meaning |
|---|---|
| `MUSIC` | music, singing or instruments |
| `TALK` | speech: podcasts, videos, calls |
| `MUSIC + TALK` | both at once, e.g. a vlog with background music |
| `SOUND` | something else: games, effects, notifications (the panel says what it heard) |
| `QUIET` | nothing is playing |

<details>
<summary>Command line options</summary>

```
python3 ray.py [--demo] [--colors {mono,system,goingdark}] [--style {bars,wave,scope}]
               [--snapshot PNG [--expanded] [--wait SECONDS]] [--version]
```

`--colors` and `--style` override the saved settings for one run. `--snapshot` renders Ray to an
image and quits (that's how the screenshots above are made: `python3 tools/make_screenshots.py`).
</details>

## How it works

1. **Listening.** Linux: `pw-record` taps the monitor of your default output. It is a *passive*
   stream that only runs while an app is playing, so it never keeps Bluetooth headphones awake.
   Windows: WASAPI loopback. macOS: the BlackHole input. Audio becomes 16 kHz mono and lives
   only in a 2-second memory buffer.
2. **Recognising.** Every 0.48 s the last 0.975 s is turned into a log-mel spectrogram and fed
   to YAMNet. The music score is the strongest of "Music", the genre/instrument classes and
   singing; the talk score is the strongest of the speech classes. Scores are smoothed over
   about 1.5 s and a new label has to win twice in a row, so it doesn't flicker. One check takes
   about 10 ms on a laptop CPU.
3. **Now playing.** Linux: MPRIS via `playerctl`. Windows: the system media transport controls
   (what the volume flyout shows). macOS: AppleScript for Spotify and Music.
4. **Drawing.** Qt (PyQt6) draws a frameless, always-on-top window; the area around the pill is
   masked off, so clicks go straight through to the windows underneath.

## Privacy

- Audio is processed in memory and discarded; nothing is recorded to disk or uploaded.
- Ray makes **no network requests** unless you turn on *Download cover art* in the settings.
  Then it downloads the album image your player points to (for Spotify, from Spotify's image
  server). Local cover art (e.g. from browsers) is shown without that option.
- Settings are a small JSON file: `~/.config/ray-music-player/` (Linux),
  `%APPDATA%\RayMusicPlayer\` (Windows), `~/Library/Application Support/RayMusicPlayer/` (macOS).

## Troubleshooting

- **It always says QUIET.** Open the settings; the bottom lines show Ray's audio and player status.
  On Linux, check that `pw-record` (or `parec`) and `pactl` are installed. On macOS, make sure
  your output is the Multi-Output Device that includes BlackHole.
- **No title, or greyed-out buttons.** Linux: install `playerctl`. Some players don't share
  what they play; Ray still shows the waveform and the music/talk label.
- **Repeat is greyed out.** That player doesn't offer repeat to other apps (browsers usually don't).
- **It covers part of my browser tabs.** Move it to another monitor in the settings, or just
  hover over it and away; collapsed it's only 320 × 34 pixels.

## Development

```
ray.py                  entry point
rayplayer/
  app.py                command line, startup
  island.py             the window: pill, pop-out panel, buttons, settings menu
  visuals.py            bars / wave / oscilloscope
  colors.py             black & white, system theme, Going Dark
  detector.py           music / talk / silence logic on top of YAMNet
  yamnet.py             YAMNet in plain numpy
  engine.py             picks the backend for this OS
  platform_linux.py     PipeWire/PulseAudio + pactl + playerctl
  platform_windows.py   WASAPI loopback + Windows media controls
  platform_macos.py     loopback device + AppleScript
  demo.py               --demo synth loop and fake player
model/                  YAMNet weights (numpy) + class names + license
tools/                  convert_yamnet.py, make_screenshots.py
tests/                  test_yamnet.py (needs scipy, espeak), test_smoke.py
```

```bash
python3 tests/test_yamnet.py   # silence, a tone, speech and a tune must get the right labels
python3 tests/test_smoke.py    # starts Ray off-screen in demo mode in every look and color
```

## Credits and license

- Ray Music Player is released under the [MIT License](LICENSE).
- [YAMNet](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet) is by Google
  and licensed under the Apache License 2.0. The converted weights and class map in `model/`
  keep that license; see [`model/README.md`](model/README.md).
- Sound class names come from Google's [AudioSet](https://research.google.com/audioset/) ontology
  (CC BY-SA 4.0).
