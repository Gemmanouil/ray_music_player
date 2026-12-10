# Help test Ray on Windows and macOS

Thanks for helping! Ray is tested on Linux. The Windows and macOS versions are written but
haven't run on a real Windows PC or Mac yet, so your test is the first one. It takes about
**15 minutes** on Windows. On a Mac, add 5 minutes to set up BlackHole.

You don't need to know Python. If a step fails, that's useful too: write down what happened
and carry on with the next step.

**Privacy:** Ray doesn't record or upload anything (see [Privacy](README.md#privacy)). Your report
contains only what you choose to write or paste into it.

## Before you start

1. Download what you need. Everything is free:
   - **Ray:** [Download ZIP](https://github.com/Gemmanouil/ray_music_player/archive/refs/heads/main.zip)
   - **Python:** [for Windows](https://www.python.org/downloads/windows/) or [for macOS](https://www.python.org/downloads/macos/)
   - **Mac only, BlackHole 2ch:** [existential.audio/blackhole](https://existential.audio/blackhole/)
   - **Optional, the Spotify app:** [spotify.com/download](https://www.spotify.com/download/)
2. Install Ray with the steps in the README: **[Windows](README.md#windows)** or **[macOS](README.md#macos)**.
   Stop before the *Start Ray* step.
3. Have something to play. The **Spotify app** is best, plus a **YouTube** video in your browser.
   You'll want one song and one video of someone talking (a podcast, an interview, a vlog).
4. Keep the terminal window open the whole time. If Ray crashes or prints an error, it shows up there.

In the commands below, Windows uses `py` and macOS uses `python3`.

## Checklist

For each step, note ✅ (works), ❌ (doesn't) or ❓ (not sure / skipped).

### A. Demo mode (no real audio)

This only checks that Ray's window works. It plays a built-in synth loop instead of listening.

| # | Do this | You should see |
|---|---|---|
| A1 | Run `py ray.py --demo` / `python3 ray.py --demo` | A small pill at the top middle of the screen with *Demo Track* and a moving waveform |
| A2 | Move the mouse over the pill, then away | It pops out into a bigger panel with buttons, then tucks itself back in |
| A3 | Pop it out and click ◐ a few times | The look changes: bars → wave → oscilloscope |
| A4 | Click ⚙ → *Colors* and try each one | The colors change straight away |
| A5 | Click ⏮ ⏯ ⏭ | The demo song changes or pauses |
| A6 | ⚙ → *Quit Ray* | Ray disappears and the terminal is ready again |

### B. Real audio

| # | Do this | You should see |
|---|---|---|
| B1 | Run `py ray.py` / `python3 ray.py` (Mac: click **Allow** on the microphone question), then play a song | Nothing shows until the song plays, then the pill fades in; pause it and the pill fades away after a few seconds |
| B2 | Play a **song** | Within a few seconds the panel says `MUSIC` and the waveform moves with the song |
| B3 | Play someone **talking** | `TALK` |
| B4 | Play something with both, e.g. a vlog with background music (optional) | `MUSIC + TALK` |
| B5 | **Pause** everything | `QUIET` after a few seconds |
| B6 | Windows: switch to other speakers or headphones (optional). Mac: skip this | Ray keeps working, because it follows your default output |

### C. Song info and buttons

| # | Do this | You should see |
|---|---|---|
| C1 | Play a song in the **Spotify app** (Mac: click **OK** when asked whether Terminal may control Spotify) | The song title in the pill; title, artist and "Spotify" in the panel |
| C2 | Use ⏮ ⏯ ⏭ in Ray's panel | Spotify skips back, pauses and plays, skips forward |
| C3 | Click 🔁 a few times | Spotify's own repeat button changes too. If 🔁 is greyed out, write that down |
| C4 | Play a **YouTube** video in your browser | Windows: the video title should appear. Mac: no title is expected, but the waveform and `MUSIC`/`TALK` should work |
| C5 | ⚙ → tick *Download cover art* (optional) | The album picture appears in the panel |

### D. Desktop behaviour

| # | Do this | You should see |
|---|---|---|
| D1 | Click just next to the pill, e.g. on a browser tab under it | The click goes to the browser, not to Ray |
| D2 | Look at the taskbar (Windows) or Dock (Mac) | No Ray icon there; it lives only at the top of the screen |
| D3 | Open a full-screen video | Note whether Ray stays visible on top. Either result is fine, just tell me which |
| D4 | ⚙ → *Colors* → *Match system theme*, then switch your system between light and dark mode | Ray changes with it |
| D5 | With two monitors: ⚙ → *Show on screen* (optional) | Ray moves to the other monitor |
| D6 | ⚙ → tick *Start Ray when I log in*, then sign out and back in (optional) | Ray starts by itself. Untick it afterwards if you don't want to keep it |
| D7 | While music plays, scroll the mouse wheel over the pill, then pop it out and drag the volume slider / click the speaker | The computer's volume changes (check the system volume icon), the speaker mutes and unmutes |
| D8 | While music plays: ⚙ → *Hide Ray*, move the mouse away, then hover over the top middle of the screen | Ray disappears, fades back in while you hover there, and disappears again when you move away |
| D9 | Open Task Manager (Ctrl+Shift+Esc) or Activity Monitor while music plays | Note the CPU % of the Python process that runs Ray |

## Send your results

Copy this, fill it in, and send it to whoever asked you to test. If you have a GitHub account,
you can also open an [issue](https://github.com/Gemmanouil/ray_music_player/issues/new) instead.

```text
Ray test report
Computer:      (e.g. Lenovo IdeaPad 5 / MacBook Air M2)
System:        (Windows: press Win+R, type winver. Mac: Apple menu > About This Mac)
Python:        (output of `py --version` or `python3 --version`)
Audio line:    (the "Audio: ..." line at the bottom of the ⚙ menu)
Players line:  (the "Players: ..." line at the bottom of the ⚙ menu)

A1  A2  A3  A4  A5  A6
B1  B2  B3  B4  B5  B6
C1  C2  C3  C4  C5
D1  D2  D3  D4  D5  D6  D7  D8  D9 (CPU %: )

What went wrong or felt weird:

Error text from the terminal (copy everything after the command you typed):
```

Screenshots help a lot. Before you send one, check it doesn't show anything private.

When you're done, see [Uninstall](README.md#uninstall) if you don't want to keep Ray.
