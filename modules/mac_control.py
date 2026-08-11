"""macOS system control: cursor, volume, mute, media playback.

Volume/mute go through `osascript` (AppleScript) -- simple and reliable.
Play/pause/next/prev simulate a real hardware media key via Quartz, which
works system-wide (Spotify, Music, YouTube in browser, etc.) instead of
being tied to one app.

Requires macOS "Accessibility" permission for whatever process runs this
script (Terminal / iTerm / your Python interpreter), or pyautogui and the
Quartz calls will silently no-op or throw. See README for setup.
"""
import subprocess
import pyautogui

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

try:
    from Quartz import (
        NSEvent,
        NSSystemDefined,
        CGEventPost,
        kCGHIDEventTap,
    )
    _HAS_QUARTZ = True
except ImportError:
    _HAS_QUARTZ = False

NX_KEYTYPE_PLAY = 16
NX_KEYTYPE_NEXT = 17
NX_KEYTYPE_PREVIOUS = 18


def _post_media_key(key_code):
    if not _HAS_QUARTZ:
        return
    for key_down in (True, False):
        flags = 0xA00 if key_down else 0xB00
        data1 = (key_code << 16) | ((0xA if key_down else 0xB) << 8)
        event = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
            NSSystemDefined, (0, 0), flags, 0, 0, 0, 8, data1, -1
        )
        CGEventPost(kCGHIDEventTap, event.CGEvent())


def media_next():
    _post_media_key(NX_KEYTYPE_NEXT)


def media_prev():
    _post_media_key(NX_KEYTYPE_PREVIOUS)


def media_play_pause():
    _post_media_key(NX_KEYTYPE_PLAY)


# ---- volume / mute ----
_volume_cache = None
_muted = False


def get_volume():
    out = subprocess.run(
        ["osascript", "-e", "output volume of (get volume settings)"],
        capture_output=True, text=True,
    )
    try:
        return int(out.stdout.strip())
    except ValueError:
        return 50


def set_volume(value):
    global _volume_cache
    value = max(0, min(100, int(value)))
    subprocess.run(["osascript", "-e", f"set volume output volume {value}"])
    _volume_cache = value
    return value


def adjust_volume(delta_percent):
    global _volume_cache
    if _volume_cache is None:
        _volume_cache = get_volume()
    return set_volume(_volume_cache + delta_percent)


def toggle_mute():
    global _muted
    _muted = not _muted
    subprocess.run(["osascript", "-e", f"set volume output muted {'true' if _muted else 'false'}"])
    return _muted


def is_muted():
    return _muted


# ---- mouse ----
_screen_w, _screen_h = pyautogui.size()


def move_cursor(norm_x, norm_y, margin=0.12):
    """norm_x/norm_y are 0-1 coords from the (mirrored) webcam frame.

    `margin` shrinks the usable frame so you don't have to physically reach
    the edge of the camera view to hit the edge of the screen.
    """
    x = (norm_x - margin) / (1 - 2 * margin)
    y = (norm_y - margin) / (1 - 2 * margin)
    x = max(0.0, min(1.0, x))
    y = max(0.0, min(1.0, y))
    pyautogui.moveTo(x * _screen_w, y * _screen_h)


_mouse_down = False


def mouse_down():
    global _mouse_down
    if not _mouse_down:
        pyautogui.mouseDown()
        _mouse_down = True


def mouse_up():
    global _mouse_down
    if _mouse_down:
        pyautogui.mouseUp()
        _mouse_down = False


def release_mouse():
    global _mouse_down
    if _mouse_down:
        pyautogui.mouseUp()
        _mouse_down = False


def mouse_click():
    pyautogui.click()

