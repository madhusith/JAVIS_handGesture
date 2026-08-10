# Jarvis Gesture Control

Control your Mac — cursor, clicks, volume, mute, media playback — with hand
gestures tracked through your webcam, rendered with a sci-fi HUD overlay.

Built with OpenCV + MediaPipe for tracking, `osascript` + Quartz for macOS
control, and pure OpenCV drawing for the HUD (no game engine needed).

## Gesture guide

| Gesture | Action |
|---|---|
| ☝️ Point (index finger only) | Move cursor |
| 🤏 Pinch (thumb + index) | Click / hold to drag |
| ✊ Fist, held briefly | Toggle mute |
| ✌️ Two fingers, move up/down | Volume up/down |
| 🖐️ Open palm, swipe left/right | Next / previous track |

## Setup (macOS)

1. **Python version**: use Python 3.10 or 3.11. MediaPipe's prebuilt wheels
   don't always keep up with the newest Python release, so if you're on
   3.12+/3.13 and installation fails, install 3.11 via `brew install python@3.11`
   or `pyenv install 3.11` and use that for the venv below.

2. **Create a virtual environment and install dependencies:**
   ```bash
   cd jarvis-gesture-control
   python3.11 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Grant permissions** (System Settings → Privacy & Security):
   - **Camera** — you'll get a prompt the first time you run the script;
     approve it for Terminal (or iTerm / whichever app launches Python).
   - **Accessibility** — required for cursor movement, clicks, and media
     keys. Add Terminal (or your terminal app) under
     *Privacy & Security → Accessibility*, then restart the terminal.

4. **Run it:**
   ```bash
   python main.py
   ```
   A window opens showing your webcam feed with the HUD. Press `q` to quit.

## Project structure

```
main.py                 # capture loop, wires tracking -> gestures -> actions -> HUD
modules/
  hand_tracker.py        # MediaPipe Hands wrapper
  gestures.py             # landmark -> gesture classification + stateful event engine
  mac_control.py          # cursor / volume / mute / media-key control
  hud.py                  # all HUD drawing (glow, skeleton, reticle, particles, panel)
```

The gesture logic is split into two layers on purpose:
- `classify()` is stateless — given one frame's landmarks, what shape is the hand.
- `GestureEngine` is stateful — turns a gesture *held over time* into a
  discrete event (e.g. a fist has to be held ~0.35s before it fires
  mute-toggle, so a fist mid-transition to another gesture doesn't
  false-trigger).

## Tuning

- `PINCH_THRESHOLD` in `gestures.py` — lower = requires a tighter pinch.
- Volume sensitivity — the `* 2.2` and `* 40` multipliers in
  `gestures.py`/`main.py` control how much hand movement maps to how much
  volume change.
- Swipe sensitivity — `dx` threshold (`0.22`) and cooldown (`0.8`s) in the
  `OPEN_PALM` branch of `GestureEngine.update`.
- Cursor smoothing — `deque(maxlen=5)` in `GestureEngine` averages the last
  5 fingertip positions; raise it for smoother-but-laggier cursor movement.

## Troubleshooting

- **Cursor doesn't move / clicks don't register**: almost always an
  Accessibility permission issue. Remove and re-add Terminal in
  *Privacy & Security → Accessibility*, then fully quit and reopen Terminal.
- **Black webcam window**: another app (Zoom, Photo Booth, etc.) may be
  holding the camera — close it and rerun.
- **Media keys don't work in some apps**: some apps intercept media keys
  differently; Spotify, Music, and most browsers respond well to this
  approach.
- **Low FPS**: drop the capture resolution in `main.py`
  (`CAP_PROP_FRAME_WIDTH/HEIGHT`), or set `max_hands=1` (already default).

## Ideas for extending (good CV talking points)

- **Custom gesture classifier**: replace the rule-based `classify()` with a
  small trained model (e.g. an MLP on landmark coordinates) to support more
  gestures reliably, including asymmetric/rotated hand poses.
- **Voice layer**: add `speech_recognition` for a hybrid "say a command,
  confirm with a gesture" interaction — closer to the actual Jarvis concept.
- **Multi-hand gestures**: `max_hands=2` in `HandTracker`, then define
  two-hand gestures (e.g. both palms out = "screenshot").
- **App-specific actions**: extend `mac_control.py` with AppleScript
  targeting specific apps (e.g. gesture-controlled Keynote slide
  advance/back).
- **On-screen menu system**: use the pinch gesture to "select" from a
  radial HUD menu instead of just clicking at the OS level.

These are also good things to mention in a CV/portfolio write-up: the
project demonstrates a real-time CV pipeline, a debounced state-machine
design for noisy sensor input, and OS-level automation — not just "used
MediaPipe."
