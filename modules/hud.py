"""All the sci-fi HUD visuals, isolated from tracking/control logic.

Theme, layout, and every visual element live here -- restyle the whole app
by editing this one file. Everything draws directly onto the BGR frame
OpenCV gives you; no extra windowing system needed.
"""
import time
import math
import cv2
import numpy as np

APP_NAME = "THANUSHIKA'S J.A.R.V.I.S."
APP_SUBTITLE = "GESTURE INTERFACE // v1.0"

THEME = {
    "primary": (255, 220, 0),        # cyan  (BGR)
    "primary_bright": (255, 255, 120),
    "accent": (0, 165, 255),         # amber/orange
    "danger": (60, 60, 255),
    "bg_panel": (35, 20, 5),
    "text": (255, 255, 255),
    "dim": (140, 110, 40),
}

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

_vignette_cache = {}


def _overlay_alpha(frame, overlay, alpha):
    cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, dst=frame)


# ---------------------------------------------------------------- skeleton
def draw_skeleton(frame, points_px, color=None, thickness=2):
    color = color or THEME["primary"]
    overlay = frame.copy()
    for a, b in HAND_CONNECTIONS:
        cv2.line(overlay, points_px[a], points_px[b], color, thickness, cv2.LINE_AA)
    _overlay_alpha(frame, overlay, 0.8)
    for p in points_px:
        draw_hex(frame, p, 4, (time.time() * 60) % 360, THEME["primary_bright"], 1)


# ------------------------------------------------------------- primitives
def draw_hex(frame, center, radius, rotation_deg, color, thickness=1, filled=False):
    pts = []
    for i in range(6):
        angle = math.radians(rotation_deg + i * 60)
        x = int(center[0] + radius * math.cos(angle))
        y = int(center[1] + radius * math.sin(angle))
        pts.append((x, y))
    pts_np = np.array(pts, dtype=np.int32)
    if filled:
        cv2.fillPoly(frame, [pts_np], color, cv2.LINE_AA)
    else:
        cv2.polylines(frame, [pts_np], True, color, thickness, cv2.LINE_AA)


def draw_dashed_ring(frame, center, radius, color, n_dashes=10, arc_len=18,
                      speed=60, thickness=2):
    t = time.time()
    start_base = (t * speed) % 360
    for i in range(n_dashes):
        start = start_base + i * (360 / n_dashes)
        cv2.ellipse(frame, center, (radius, radius), 0, start, start + arc_len,
                    color, thickness, cv2.LINE_AA)


# --------------------------------------------------------------- reticle
def draw_reticle(frame, center, dwell_progress=0.0):
    """Arc-reactor style targeting ring around the active fingertip."""
    t = time.time()
    draw_hex(frame, center, 30, (t * 40) % 360, THEME["primary"], 1)
    draw_hex(frame, center, 42, (-t * 25) % 360, THEME["accent"], 1)
    cv2.circle(frame, center, 52, THEME["primary"], 1, cv2.LINE_AA)
    draw_dashed_ring(frame, center, 60, THEME["primary_bright"], n_dashes=8,
                     arc_len=16, speed=70, thickness=2)
    cv2.circle(frame, center, 3, THEME["text"], -1, cv2.LINE_AA)

    # Draw dwell click progress ring
    if dwell_progress > 0.0:
        cv2.ellipse(frame, center, (70, 70), -90, 0, int(360 * dwell_progress), THEME["accent"], 3, cv2.LINE_AA)


# --------------------------------------------------------------- trail
class ParticleTrail:
    def __init__(self, max_len=14):
        self.points = []
        self.max_len = max_len

    def add(self, point):
        self.points.append(point)
        if len(self.points) > self.max_len:
            self.points.pop(0)

    def clear(self):
        self.points = []

    def draw(self, frame, color=None):
        color = color or THEME["primary_bright"]
        n = len(self.points)
        if n == 0:
            return
        for i, p in enumerate(self.points):
            alpha = (i + 1) / n * 0.5
            r = max(1, int(6 * (i + 1) / n))
            overlay = frame.copy()
            cv2.circle(overlay, p, r, color, -1, cv2.LINE_AA)
            _overlay_alpha(frame, overlay, alpha)


# ----------------------------------------------------------- frame chrome
def draw_corner_brackets(frame, color=None, length=34, thickness=2, margin=12):
    color = color or THEME["primary"]
    h, w = frame.shape[:2]
    corners = [
        [(margin, margin + length), (margin, margin), (margin + length, margin)],
        [(w - margin - length, margin), (w - margin, margin), (w - margin, margin + length)],
        [(margin, h - margin - length), (margin, h - margin), (margin + length, h - margin)],
        [(w - margin - length, h - margin), (w - margin, h - margin), (w - margin, h - margin - length)],
    ]
    for corner in corners:
        for i in range(len(corner) - 1):
            cv2.line(frame, corner[i], corner[i + 1], color, thickness, cv2.LINE_AA)


def draw_vignette(frame, strength=0.4):
    h, w = frame.shape[:2]
    key = (h, w)
    mask = _vignette_cache.get(key)
    if mask is None:
        Y, X = np.ogrid[:h, :w]
        cx, cy = w / 2, h / 2
        dist = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        maxdist = np.sqrt(cx ** 2 + cy ** 2)
        mask = np.clip(dist / maxdist, 0, 1) ** 2
        _vignette_cache[key] = mask
    dark = (frame.astype(np.float32) * (1 - mask[..., None] * strength)).astype(np.uint8)
    frame[:] = dark


def draw_scanlines(frame, spacing=4, alpha=0.04):
    overlay = frame.copy()
    h, w = frame.shape[:2]
    for y in range(0, h, spacing):
        cv2.line(overlay, (0, y), (w, y), (0, 0, 0), 1)
    _overlay_alpha(frame, overlay, alpha)


# ------------------------------------------------------------- mini radar
def draw_radar(frame, origin, radius=44):
    overlay = frame.copy()
    for frac in (1.0, 0.66, 0.33):
        cv2.circle(overlay, origin, int(radius * frac), THEME["primary"], 1, cv2.LINE_AA)
    cv2.line(overlay, (origin[0] - radius, origin[1]), (origin[0] + radius, origin[1]),
              THEME["primary"], 1, cv2.LINE_AA)
    cv2.line(overlay, (origin[0], origin[1] - radius), (origin[0], origin[1] + radius),
              THEME["primary"], 1, cv2.LINE_AA)
    _overlay_alpha(frame, overlay, 0.7)

    angle = math.radians((time.time() * 120) % 360)
    x2 = int(origin[0] + radius * math.cos(angle))
    y2 = int(origin[1] + radius * math.sin(angle))
    sweep = frame.copy()
    cv2.line(sweep, origin, (x2, y2), THEME["primary_bright"], 2, cv2.LINE_AA)
    _overlay_alpha(frame, sweep, 0.9)
    cv2.putText(frame, "SCAN", (origin[0] - 18, origin[1] + radius + 16),
                cv2.FONT_HERSHEY_SIMPLEX, 0.35, THEME["dim"], 1, cv2.LINE_AA)


# ------------------------------------------------------------- volume bar
def draw_volume_bar(frame, x, y, width, height, volume, muted, segments=10):
    seg_w = width // segments
    filled = int((volume / 100) * segments)
    for i in range(segments):
        sx = x + i * seg_w
        if muted:
            color = THEME["danger"]
        else:
            color = THEME["primary_bright"] if i < filled else (60, 60, 60)
        cv2.rectangle(frame, (sx, y), (sx + seg_w - 3, y + height), color, -1)


# ------------------------------------------------------------- telemetry
def draw_telemetry(frame, hand):
    h, w = frame.shape[:2]
    lines = []
    if hand:
        x, y, _ = hand["landmarks"][8]
        lines.append(f"IDX_X   {x:.3f}")
        lines.append(f"IDX_Y   {y:.3f}")
        lines.append(f"HAND    {hand['handedness'].upper()}")
        lines.append("LOCK    TARGET")
    else:
        lines.append("LOCK    NONE")
        lines.append("STANDBY")

    panel_w = 168
    panel_x = w - panel_w - 14
    panel_h = 22 * len(lines) + 16
    overlay = frame.copy()
    cv2.rectangle(overlay, (panel_x, 40), (panel_x + panel_w, 40 + panel_h), THEME["bg_panel"], -1)
    _overlay_alpha(frame, overlay, 0.45)
    cv2.rectangle(frame, (panel_x, 40), (panel_x + panel_w, 40 + panel_h), THEME["primary"], 1, cv2.LINE_AA)
    for i, line in enumerate(lines):
        cv2.putText(frame, line, (panel_x + 10, 62 + i * 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, THEME["primary_bright"], 1, cv2.LINE_AA)


# ----------------------------------------------------------------- panel
def draw_hud_panel(frame, gesture, mode, volume, muted, fps):
    h, w = frame.shape[:2]
    panel_w, panel_h = 340, 150
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (panel_w, panel_h), THEME["bg_panel"], -1)
    _overlay_alpha(frame, overlay, 0.5)
    cv2.rectangle(frame, (0, 0), (panel_w, panel_h), THEME["primary"], 1, cv2.LINE_AA)
    cv2.line(frame, (0, 40), (panel_w, 40), THEME["dim"], 1, cv2.LINE_AA)

    cv2.putText(frame, APP_NAME, (14, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                THEME["primary_bright"], 1, cv2.LINE_AA)
    cv2.putText(frame, APP_SUBTITLE, (14, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.34,
                THEME["dim"], 1, cv2.LINE_AA)

    cv2.putText(frame, f"GESTURE : {gesture}", (14, 62),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, THEME["text"], 1, cv2.LINE_AA)
    cv2.putText(frame, f"MODE    : {mode}", (14, 84),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, THEME["text"], 1, cv2.LINE_AA)

    cv2.putText(frame, "VOLUME  :", (14, 106),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, THEME["text"], 1, cv2.LINE_AA)
    draw_volume_bar(frame, 118, 96, 170, 12, volume, muted)
    if muted:
        cv2.putText(frame, "MUTED", (118, 128), cv2.FONT_HERSHEY_SIMPLEX, 0.4,
                    THEME["danger"], 1, cv2.LINE_AA)
    else:
        cv2.putText(frame, f"{volume}%", (118, 128), cv2.FONT_HERSHEY_SIMPLEX, 0.4,
                    THEME["dim"], 1, cv2.LINE_AA)

    cv2.putText(frame, f"FPS: {fps:.0f}", (14, 142),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, THEME["primary_bright"], 1, cv2.LINE_AA)


# -------------------------------------------------------------- boot seq
def run_boot_sequence(cap, window_name, user_name="THANUSHIKA", duration_per_line=0.5):
    """Plays a short animated boot screen over the live (darkened) camera
    feed before the main loop starts. Returns False if the user quits early."""
    lines = [
        "INITIALIZING NEURAL INTERFACE...",
        "CALIBRATING OPTICAL SENSORS...",
        "LOADING GESTURE ENGINE...",
        "SYSTEM ONLINE.",
    ]
    start = time.time()
    total = duration_per_line * (len(lines) + 1.5)

    while True:
        ok, frame = cap.read()
        if not ok:
            return True
        frame = cv2.flip(frame, 1)
        frame = (frame.astype(np.float32) * 0.22).astype(np.uint8)
        h, w = frame.shape[:2]
        elapsed = time.time() - start
        shown = int(elapsed / duration_per_line) + 1

        cv2.putText(frame, f"WELCOME, {user_name.upper()}",
                    (w // 2 - 170, h // 2 - 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.85, THEME["primary_bright"], 2, cv2.LINE_AA)
        for i in range(min(shown, len(lines))):
            cv2.putText(frame, lines[i], (w // 2 - 170, h // 2 - 10 + i * 28),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, THEME["primary"], 1, cv2.LINE_AA)

        bar_w = 340
        prog = min(1.0, elapsed / total)
        cv2.rectangle(frame, (w // 2 - bar_w // 2, h // 2 + 110),
                      (w // 2 + bar_w // 2, h // 2 + 122), THEME["dim"], 1, cv2.LINE_AA)
        cv2.rectangle(frame, (w // 2 - bar_w // 2, h // 2 + 110),
                      (w // 2 - bar_w // 2 + int(bar_w * prog), h // 2 + 122),
                      THEME["primary_bright"], -1)

        draw_corner_brackets(frame)
        cv2.imshow(window_name, frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            return False
        if elapsed > total:
            return True
