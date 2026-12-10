<p align="center">
  <img src="assets/ray.svg" width="96" alt="Ray Music Player icon">
</p>

<h1 align="center">Ray Music Player</h1>

<p align="center">
  A small island at the top of your screen that listens to whatever your computer plays
  (Spotify, a YouTube video, anything) and tells you whether it's <b>music</b>, <b>talk</b> or
  <b>silence</b>, with a live waveform.<br>
  It only shows up while something is playing, and when you hover over it, it pops out
  with the song, player controls and a bigger visualizer.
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
| **Windows 10/11** (Intel/AMD and ARM) | 🧪 experimental, not yet tested on real hardware | WASAPI loopback | Windows media controls |
| **macOS 12+** (Intel and Apple Silicon) | 🧪 experimental, not yet tested on real hardware | a loopback driver such as [BlackHole](https://github.com/ExistentialAudio/BlackHole) | Spotify and Apple Music (AppleScript) |

> 🧪 **Have a Windows PC or a Mac? Please help test!** Follow the install steps below, then the
> 15-minute checklist in **[TESTING.md](TESTING.md)**, and send back what you saw.
> You don't need to know Python: every step is copy and paste.

## Install and run

### What you need (all free)

| What | Download | Who needs it |
|---|---|---|
| **Ray** itself (includes the sound-recognition model) | [**Download ZIP**](https://github.com/Gemmanouil/ray_music_player/archive/refs/heads/main.zip) | everyone |
| **Python 3.11 or newer** (the newest is fine) | [Windows](https://www.python.org/downloads/windows/) · [macOS](https://www.python.org/downloads/macos/) | Windows and macOS (Linux already has it) |
| **BlackHole 2ch**, a free audio driver that lets Ray hear your Mac's sound | [existential.audio/blackhole](https://existential.audio/blackhole/) (or with [Homebrew](https://brew.sh/): `brew install blackhole-2ch`) | macOS only |
| **Spotify** app (optional: the best player for testing song titles and buttons) | [spotify.com/download](https://www.spotify.com/download/) | optional |
| **Microsoft Visual C++ Redistributable** (only if Ray says *DLL load failed*) | [Intel/AMD PCs (x64)](https://aka.ms/vs/17/release/vc_redist.x64.exe) · [ARM PCs (ARM64)](https://aka.ms/vs/17/release/vc_redist.arm64.exe) | Windows, only if needed |

You don't download the Python libraries yourself: the install step below gets them with `pip`
from [PyPI](https://pypi.org/). For the curious, they are [PyQt6](https://pypi.org/project/PyQt6/)
(the window and drawing) and [numpy](https://pypi.org/project/numpy/) (the sound recognition).
On Windows and macOS there is also [soundcard](https://pypi.org/project/soundcard/) (hearing system audio).
Windows adds [winrt](https://pypi.org/project/winrt-Windows.Media.Control/) (song info and buttons)
and [pycaw](https://pypi.org/project/pycaw/) (volume),
and macOS adds [pyobjc](https://pypi.org/project/pyobjc-framework-Cocoa/) (hides the Dock icon).

### Get the files

Click [**Download ZIP**](https://github.com/Gemmanouil/ray_music_player/archive/refs/heads/main.zip)
(or the green **Code** button at the top of this page → **Download ZIP**) and unzip it
(Windows: right-click the ZIP → *Extract All…*; macOS: double-click it). That gives you a folder
called `ray_music_player-main`. You don't need git, but if you have it:

```bash
git clone https://github.com/Gemmanouil/ray_music_player.git
cd ray_music_player
```

Then follow the steps for your system: [Linux](#linux) · [Windows](#windows) · [macOS](#macos).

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

Windows 10 or 11, on a normal PC or an ARM laptop (Snapdragon). Nothing extra is needed for
audio: Windows lets Ray hear what your speakers play.

1. **Install Python.** Go to [python.org/downloads](https://www.python.org/downloads/), click the
   big **Download Python** button and run the installer. On its first screen tick
   **Add python.exe to PATH**, then click **Install Now**.
2. **Open a terminal in the Ray folder.** Open the `ray_music_player-main` folder in File Explorer,
   click the address bar at the top, type `cmd` and press Enter. A black window opens in that folder.
3. **Install what Ray needs.** You only do this once, and it takes a minute or two. Paste this and
   press Enter:

   ```bat
   py -m pip install --prefer-binary -r requirements.txt
   ```

4. **Start Ray:**

   ```bat
   py ray.py
   ```

   Play some music: Ray appears at the top middle of your screen. Hover over it.
   (While nothing is playing it stays hidden; that's normal.)
   While you're testing, keep the black window open: if something goes wrong, the error shows
   up there. Closing that window also closes Ray.

Afterwards you can start Ray without the black window: double-click **`run_windows.bat`**, or
turn on *Start Ray when I log in* in Ray's ⚙ settings. If Windows asks whether to run the
file, click **Run** (or **More info → Run anyway**). It is a tiny script; open it in Notepad to see what it does.

### macOS

macOS 12 or newer, on Intel or Apple Silicon. macOS doesn't let apps hear what the computer
plays, so first you install **BlackHole**, a free audio driver that hands Ray a copy of the
sound. Setting it up takes about 5 minutes.

1. **Install Python** from [python.org/downloads](https://www.python.org/downloads/): click
   **Download Python** and open the `.pkg`. The `python3` that comes with macOS is too old (3.9).
   Then open **Terminal** (press ⌘ Space, type *Terminal*, press Return) and check:

   ```bash
   python3 --version        # must say 3.11 or higher; if not, close Terminal and open it again
   ```

2. **Install BlackHole 2ch.** Download it from [existential.audio/blackhole](https://existential.audio/blackhole/)
   (free; they ask for an email address to send the link) and run the installer. With Homebrew:
   `brew install blackhole-2ch`.
3. **Send your sound to both your speakers and BlackHole.**
   1. Open **Audio MIDI Setup** (⌘ Space, type *Audio MIDI*).
   2. Click **+** at the bottom left and choose **Create Multi-Output Device**.
   3. Tick your speakers or headphones **and** *BlackHole 2ch*. Set your speakers as the
      *Primary Device* and tick *Drift Correction* next to BlackHole.
   4. In **System Settings → Sound → Output**, choose **Multi-Output Device**. (On macOS 12
      it's called *System Preferences*; the other steps are the same.)

   You should still hear everything as usual. (BlackHole missing from the list? Restart the Mac.)
   The volume keys don't work on a Multi-Output Device; that's a macOS limitation. Set the
   volume before you switch, or switch back to your speakers when you're done.
4. **Go to the Ray folder in Terminal.** Type `cd ` (with a space after it), drag the
   `ray_music_player-main` folder from Finder onto the Terminal window, and press Return.
5. **Install what Ray needs.** You only do this once:

   ```bash
   python3 -m pip install --prefer-binary -r requirements.txt
   ```

   `--prefer-binary` matters on macOS 12 and 13: without it, pip tries to compile Qt from source and fails.
6. **Start Ray:**

   ```bash
   python3 ray.py
   ```

   Ray appears at the top middle of your screen, just below the menu bar. It has no Dock icon.
   To quit, use ⚙ → *Quit Ray*, or press Ctrl+C in Terminal. macOS asks two questions; say yes to both:
   - *"Terminal" would like to access the microphone*: click **Allow**. This is how macOS
     labels the BlackHole input. Ray only ever opens BlackHole, never your real microphone.
     The orange dot in the menu bar shows that an input is in use.
   - *"Terminal" wants access to control "Spotify"* (or *"Music"*), when one of them is playing:
     click **OK**. That lets Ray show the song and makes the ⏮ ⏯ ⏭ buttons work.

Afterwards you can start Ray by double-clicking **`run_macos.command`**. The first time,
macOS may say it can't verify the file. Open **System Settings → Privacy & Security**, scroll
down and click **Open Anyway**. On macOS 14 and older you can instead Control-click the file →
**Open** → **Open**.

## Using Ray

- Ray is **only there while something plays.** The pill fades in when a player starts (or
  when Ray hears music from an app without media controls) and fades out a few seconds after
  it stops. To keep it on screen all the time, untick ⚙ → *Hide when nothing is playing*.
- **Hover** over the pill to pop it out; move the mouse away and it tucks itself back in.
  Clicking the small pill does nothing, so you can't open it by accident.
- **Right-click** it (on a Mac: two-finger click or Control-click) or press **⚙** for the settings.
- Buttons: **⚙** settings · **🔈** mute + volume slider · **⏮ ⏯ ⏭** · **🔁** repeat (off → playlist → this song) · **◐** next look.
- **Volume:** scroll the mouse wheel over the pill (small or popped out) to turn the computer's
  volume up or down, 5 % per notch; the small pill shows "Volume 45%" for a moment. In the panel,
  drag the slider or click the speaker to mute. It sets the main output device (Linux: `pactl`,
  Windows: pycaw, macOS: AppleScript), the same volume as your desktop's volume key.
- **Hide Ray:** ⚙ → *Hide Ray*. The pill turns invisible, even while music plays. Hover over
  its spot at the top of the screen and it fades back in (and pops out as usual); move away and
  it disappears again. It stays hidden after a restart or login. Untick ⚙ → *Hide Ray*, or open
  Ray again (app menu, or `python3 ray.py`), to keep it visible. `ray.py --toggle` switches it;
  bind that to a keyboard shortcut if you like.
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

First open Ray's ⚙ settings: the two grey lines at the bottom say what Ray hears (*Audio: ...*)
and where it gets song info (*Players: ...*). If something is wrong, the reason is usually there.

- **I can't find Ray.** It's a small pill at the top middle of your main screen (on a Mac,
  just below the menu bar), and it's hidden while nothing is playing: play a song (or try
  `--demo`). If the terminal says *Ray is already running*, it is: look on your other monitors,
  or play something and quit it with ⚙ → *Quit Ray*, then start it again.
- **It always says QUIET.** Linux: check that `pw-record` (or `parec`) and `pactl` are installed.
  Windows: Ray listens to your *default* output, so make sure the sound plays through that device.
  macOS: see below.
- **No title, or greyed-out buttons.** Linux: install `playerctl`. Some players don't share
  what they play; Ray still shows the waveform and the music/talk label.
- **Repeat is greyed out.** That player doesn't offer repeat to other apps (browsers usually don't).
- **It covers part of my browser tabs.** Move it to another monitor in the settings, or just
  hover over it and away; collapsed it's only 320 × 34 pixels.

<details>
<summary><b>Windows problems</b></summary>

- **`'py' is not recognized`.** Python came from the Microsoft Store or was installed without the
  launcher. Use `python` instead of `py` in the commands, or reinstall Python from python.org.
- **Typing `python` opens the Microsoft Store.** That's a Windows shortcut, not Python. Use `py`.
- **`DLL load failed while importing QtCore`** (or another *DLL load failed*). Install the Microsoft
  Visual C++ Redistributable ([Intel/AMD PCs](https://aka.ms/vs/17/release/vc_redist.x64.exe),
  [ARM PCs](https://aka.ms/vs/17/release/vc_redist.arm64.exe)), then start Ray again.
- **pip fails with *Failed building wheel* or *Microsoft Visual C++ 14.0 is required*.** Run
  `py -m pip install --upgrade pip`, then the install command again, exactly as written
  (with `--prefer-binary`).
- **No song title.** Ray shows what Windows' own media box shows (the one that appears when you
  press a media key or change the volume). Spotify, Edge, Chrome, Firefox and Media Player all
  appear there; if your player doesn't, Ray can't see it either.
</details>

<details>
<summary><b>macOS problems</b></summary>

- **`python3 --version` still says 3.9, or a pop-up offers *command line developer tools*.**
  That's Apple's old Python: cancel the pop-up, install Python from python.org, then quit
  Terminal completely (⌘ Q) and open it again.
- **pip says *externally-managed-environment*.** You're using Homebrew's Python. Use a virtual
  environment instead, then start Ray the same way:

  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  python -m pip install --prefer-binary -r requirements.txt
  python ray.py
  ```

- **pip tries to build PyQt6 and fails.** Add `--prefer-binary` to the install command (see step 5).
- **`run_macos.command` says you don't have permission.** In Terminal, in the Ray folder, run
  `chmod +x run_macos.command` once.
- **It always says QUIET.** In System Settings → Sound → Output, the *Multi-Output Device* must be
  selected. The *Audio* line in ⚙ should name BlackHole; if it says to install BlackHole, the
  driver isn't there yet (restart the Mac after installing it). If you clicked *Don't Allow* on
  the microphone question, turn **Terminal** on in System Settings → Privacy & Security →
  **Microphone**, then quit and restart Ray.
- **No song title.** On a Mac, Ray reads the **Spotify app** and **Apple Music**. Browsers
  (YouTube etc.) still get the waveform and the music/talk label, but no title. If you
  clicked *Don't Allow* earlier: System Settings → Privacy & Security → **Automation** →
  Terminal → tick Spotify and Music.
- **I can't hear anything any more.** Your speakers must be ticked in the Multi-Output Device.
  Or simply switch the output back to your speakers.
</details>

## Uninstall

1. In ⚙, turn off *Start Ray when I log in* (if you turned it on), then choose *Quit Ray*.
2. Delete the Ray folder, and its settings folder (listed under [Privacy](#privacy)).
3. Optional: remove the Python packages Ray installed:
   `py -m pip uninstall -y -r requirements.txt` (Windows) or
   `python3 -m pip uninstall -y -r requirements.txt` (macOS).
4. macOS only: switch System Settings → Sound → Output back to your speakers, and in Audio MIDI Setup
   select the Multi-Output Device and click **−**. To remove BlackHole: `brew uninstall blackhole-2ch`,
   or delete `/Library/Audio/Plug-Ins/HAL/BlackHole2ch.driver` (Finder → Go → Go to Folder…) and
   restart the Mac.

## Development

```
ray.py                  entry point
rayplayer/
  app.py                command line, startup
  island.py             the window: pill, pop-out panel, buttons, settings menu
  volume.py             system volume per OS (pactl / pycaw / AppleScript)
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
tests/                  test_yamnet.py (needs scipy, espeak), test_smoke.py, test_autohide.py,
                        test_volume_hide.py
```

```bash
python3 tests/test_yamnet.py   # silence, a tone, speech and a tune must get the right labels
python3 tests/test_smoke.py    # starts Ray off-screen in demo mode in every look and color
python3 tests/test_autohide.py # hidden while paused, fades in/out with playback, hover-only pop-out
python3 tests/test_volume_hide.py  # wheel/slider/mute on a pretend volume, Hide Ray + bring it back
```

## Credits and license

- Ray Music Player is released under the [MIT License](LICENSE).
- [YAMNet](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet) is by Google
  and licensed under the Apache License 2.0. The converted weights and class map in `model/`
  keep that license; see [`model/README.md`](model/README.md).
- Sound class names come from Google's [AudioSet](https://research.google.com/audioset/) ontology
  (CC BY-SA 4.0).
