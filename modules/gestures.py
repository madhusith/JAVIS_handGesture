"""Turns raw hand landmarks into named gestures, and named gestures (held
over multiple frames) into discrete action events.

Two layers on purpose:
  1. classify() - stateless, single-frame: "what shape is the hand right now"
  2. GestureEngine - stateful, multi-frame: "the hand has been a fist for
     0.35s, that's a mute-toggle" / "two fingers moved up, that's +volume"

Keeping these separate makes both easy to tune independently -- e.g. you can
retune pinch sensitivity without touching the debounce/cooldown logic.
"""
import math
import time
from collections import deque

# MediaPipe Hands landmark indices
WRIST = 0
THUMB_TIP, THUMB_IP = 4, 3
INDEX_TIP, INDEX_PIP, INDEX_MCP = 8, 6, 5
MIDDLE_TIP, MIDDLE_PIP, MIDDLE_MCP = 12, 10, 9
RING_TIP, RING_PIP = 16, 14
PINKY_TIP, PINKY_PIP = 20, 18

PINCH_THRESHOLD = 0.45  # relative to hand scale; lower = must pinch tighter

DWELL_DURATION = 0.8     # seconds to hold still to click
DWELL_MAX_RADIUS = 0.012  # max movement allowed (normalized coords) to count as still

GESTURE_NAMES = {
    "FIST": "Fist",
    "OPEN_PALM": "Open Palm",
    "POINT": "Pointing",
    "TWO_FINGER": "Two Finger",
    "PINCH": "Pinch",
    "UNKNOWN": "\u2014",
}


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def hand_scale(landmarks):
    """Wrist-to-middle-knuckle distance. Used to normalize pinch distance so
    gestures work the same whether your hand is close to or far from the camera."""
    return _dist(landmarks[WRIST], landmarks[MIDDLE_MCP]) + 1e-6


def fingers_up(landmarks, handedness):
    """Returns [thumb, index, middle, ring, pinky], each 1 (extended) or 0 (curled)."""
    fingers = []
    if handedness == "Right":
        fingers.append(1 if landmarks[THUMB_TIP][0] < landmarks[THUMB_IP][0] else 0)
    else:
        fingers.append(1 if landmarks[THUMB_TIP][0] > landmarks[THUMB_IP][0] else 0)

    for tip, pip in ((INDEX_TIP, INDEX_PIP), (MIDDLE_TIP, MIDDLE_PIP),
                      (RING_TIP, RING_PIP), (PINKY_TIP, PINKY_PIP)):
        fingers.append(1 if landmarks[tip][1] < landmarks[pip][1] else 0)
    return fingers


def pinch_amount(landmarks):
    """0 = fingers fully apart, 1 = fully pinched."""
    scale = hand_scale(landmarks)
    d = _dist(landmarks[THUMB_TIP], landmarks[INDEX_TIP])
    normalized = d / scale
    return max(0.0, min(1.0, 1.0 - normalized / PINCH_THRESHOLD))


def pinch_middle_amount(landmarks):
    """0 = fingers fully apart, 1 = fully pinched."""
    scale = hand_scale(landmarks)
    d = _dist(landmarks[THUMB_TIP], landmarks[MIDDLE_TIP])
    normalized = d / scale
    return max(0.0, min(1.0, 1.0 - normalized / PINCH_THRESHOLD))


def classify(fingers, pinching, pinching_middle):
    if pinching:
        return "PINCH"
    if pinching_middle:
        return "PINCH_MIDDLE"
    total = sum(fingers)
    if total == 0:
        return "FIST"
    if total == 5:
        return "OPEN_PALM"
    if fingers == [0, 1, 0, 0, 0]:
        return "POINT"
    if fingers == [0, 1, 1, 0, 0]:
        return "TWO_FINGER"
    if fingers == [0, 1, 1, 1, 0]:
        return "THREE_FINGER"
    return "UNKNOWN"


class GestureEngine:
    """Consumes one hand reading per frame, emits an events dict describing
    what actions (if any) should fire this frame."""

    def __init__(self):
        self.smooth_pos = deque(maxlen=5)
        self.pinch_active = False
        self.pinch_middle_active = False
        self.fist_hold_start = None
        self.fist_triggered = False
        self.volume_gesture_start_y = None
        self.last_volume_time = 0.0
        self.scroll_gesture_start_y = None
        self.last_scroll_time = 0.0
        self.swipe_start_x = None
        self.swipe_start_time = None
        self.last_swipe_time = 0.0
        self.current_gesture = "UNKNOWN"
        self.dwell_anchor = None
        self.dwell_start_time = None
        self.dwell_triggered = False

    def update(self, hand):
        events = {
            "gesture": "UNKNOWN",
            "cursor_pos": None,   # (x, y) normalized 0-1
            "pinch_down": False,
            "pinch_up": False,
            "pinch_held": False,
            "pinch_middle_down": False,
            "pinch_middle_up": False,
            "mute_toggle": False,
            "volume_delta": 0.0,
            "scroll_delta": 0.0,
            "media": None,        # "next" | "prev"
            "dwell_progress": 0.0,
            "dwell_click": False,
        }

        if hand is None:
            self._reset_holds()
            return events

        landmarks = hand["landmarks"]
        handedness = hand["handedness"]
        fingers = fingers_up(landmarks, handedness)
        pinch = pinch_amount(landmarks) > 0.6
        pinch_middle = pinch_middle_amount(landmarks) > 0.6
        gesture = classify(fingers, pinch, pinch_middle)
        events["gesture"] = gesture
        self.current_gesture = gesture

        # --- cursor tracking (index fingertip), active for POINT, PINCH, PINCH_MIDDLE ---
        if gesture in ("POINT", "PINCH", "PINCH_MIDDLE"):
            x, y, _ = landmarks[INDEX_TIP]
            self.smooth_pos.append((x, y))
            avg_x = sum(p[0] for p in self.smooth_pos) / len(self.smooth_pos)
            avg_y = sum(p[1] for p in self.smooth_pos) / len(self.smooth_pos)
            events["cursor_pos"] = (avg_x, avg_y)
        else:
            self.smooth_pos.clear()

        # --- dwell click logic during POINT gesture ---
        if gesture == "POINT" and events["cursor_pos"]:
            curr_pos = events["cursor_pos"]
            if self.dwell_anchor is None:
                self.dwell_anchor = curr_pos
                self.dwell_start_time = time.time()
                self.dwell_triggered = False
            else:
                dist = _dist(curr_pos, self.dwell_anchor)
                if dist < DWELL_MAX_RADIUS:
                    elapsed = time.time() - self.dwell_start_time
                    events["dwell_progress"] = min(1.0, elapsed / DWELL_DURATION)
                    if elapsed >= DWELL_DURATION and not self.dwell_triggered:
                        events["dwell_click"] = True
                        self.dwell_triggered = True
                else:
                    self.dwell_anchor = curr_pos
                    self.dwell_start_time = time.time()
                    self.dwell_triggered = False
        else:
            self.dwell_anchor = None
            self.dwell_start_time = None
            self.dwell_triggered = False

        # --- pinch edge detection -> click / drag ---
        if gesture == "PINCH" and not self.pinch_active:
            self.pinch_active = True
            events["pinch_down"] = True
        elif gesture == "PINCH" and self.pinch_active:
            events["pinch_held"] = True
        elif gesture != "PINCH" and self.pinch_active:
            self.pinch_active = False
            events["pinch_up"] = True

        # --- pinch middle edge detection -> right click ---
        if gesture == "PINCH_MIDDLE" and not self.pinch_middle_active:
            self.pinch_middle_active = True
            events["pinch_middle_down"] = True
        elif gesture != "PINCH_MIDDLE" and self.pinch_middle_active:
            self.pinch_middle_active = False
            events["pinch_middle_up"] = True

        # --- fist held ~0.35s -> mute toggle (fires once per fist) ---
        if gesture == "FIST":
            if self.fist_hold_start is None:
                self.fist_hold_start = time.time()
            elif not self.fist_triggered and time.time() - self.fist_hold_start > 0.35:
                events["mute_toggle"] = True
                self.fist_triggered = True
        else:
            self.fist_hold_start = None
            self.fist_triggered = False

        # --- two-finger vertical drag -> relative volume change ---
        if gesture == "TWO_FINGER":
            _, y, _ = landmarks[INDEX_TIP]
            if self.volume_gesture_start_y is None:
                self.volume_gesture_start_y = y
            else:
                now = time.time()
                if now - self.last_volume_time > 0.08:
                    delta = self.volume_gesture_start_y - y  # moving up = positive
                    if abs(delta) > 0.02:
                        events["volume_delta"] = delta * 2.2
                        self.volume_gesture_start_y = y
                        self.last_volume_time = now
        else:
            self.volume_gesture_start_y = None

        # --- three-finger vertical drag -> relative scroll change ---
        if gesture == "THREE_FINGER":
            _, y, _ = landmarks[INDEX_TIP]
            if self.scroll_gesture_start_y is None:
                self.scroll_gesture_start_y = y
            else:
                now = time.time()
                if now - self.last_scroll_time > 0.08:
                    delta = self.scroll_gesture_start_y - y  # moving up = positive
                    if abs(delta) > 0.02:
                        events["scroll_delta"] = delta * 40.0
                        self.scroll_gesture_start_y = y
                        self.last_scroll_time = now
        else:
            self.scroll_gesture_start_y = None

        # --- open palm fast horizontal swipe -> next/prev track ---
        if gesture == "OPEN_PALM":
            x = landmarks[WRIST][0]
            now = time.time()
            if self.swipe_start_x is None:
                self.swipe_start_x = x
                self.swipe_start_time = now
            else:
                elapsed = now - self.swipe_start_time
                if elapsed < 0.4:
                    dx = x - self.swipe_start_x
                    if abs(dx) > 0.22 and now - self.last_swipe_time > 0.8:
                        # frame is mirrored, so a leftward hand move = dx < 0
                        events["media"] = "next" if dx < 0 else "prev"
                        self.last_swipe_time = now
                        self.swipe_start_x = x
                        self.swipe_start_time = now
                else:
                    self.swipe_start_x = x
                    self.swipe_start_time = now
        else:
            self.swipe_start_x = None
            self.swipe_start_time = None

        return events

    def _reset_holds(self):
        self.smooth_pos.clear()
        self.pinch_active = False
        self.pinch_middle_active = False
        self.fist_hold_start = None
        self.fist_triggered = False
        self.volume_gesture_start_y = None
        self.scroll_gesture_start_y = None
        self.swipe_start_x = None
        self.current_gesture = "UNKNOWN"
        self.dwell_anchor = None
        self.dwell_start_time = None
        self.dwell_triggered = False
