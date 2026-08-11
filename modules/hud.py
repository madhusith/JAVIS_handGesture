"""All the sci-fi HUD visuals, isolated from tracking/control logic.

Theme, layout, and every visual element live here. Draws directly onto a 1280x720 BGR frame.
"""
import time
import math
import cv2
import numpy as np

APP_NAME = "JAVIS"
APP_SUBTITLE = "INTELLIGENT ASSISTANT"
APP_VERSION = "v2.0.1"

THEME = {
    "primary": (255, 229, 0),        # Cyan (BGR)
    "primary_bright": (255, 255, 120),
    "accent": (0, 165, 255),         # Amber/Orange
    "danger": (60, 60, 255),
    "success": (100, 255, 0),
    "bg_panel": (35, 20, 5),         # Translucent BGR dark blue/gray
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


# ------------------------------------------------------------- drawing helpers
def draw_panel_border(frame, top_left, bottom_right, title=""):
    """Draws a sci-fi panel container with corner notches and glowing borders."""
    overlay = frame.copy()
    cv2.rectangle(overlay, top_left, bottom_right, THEME["bg_panel"], -1)
    _overlay_alpha(frame, overlay, 0.45)

    # Panel border
    cv2.rectangle(frame, top_left, bottom_right, THEME["primary"], 1, cv2.LINE_AA)
    
    # Bottom accent notch
    bx, by = bottom_right
    tx, ty = top_left
    cv2.line(frame, (bx - 20, by), (bx, by), THEME["primary"], 2, cv2.LINE_AA)
    cv2.line(frame, (bx, by - 20), (bx, by), THEME["primary"], 2, cv2.LINE_AA)

    # Title
    if title:
        cv2.putText(frame, title, (tx + 10, ty + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.38, THEME["text"], 1, cv2.LINE_AA)
        cv2.line(frame, (tx + 10, ty + 24), (tx + 50, ty + 24), THEME["primary"], 1, cv2.LINE_AA)


# ------------------------------------------------------------- MAIN HUD DRAWING
def draw_dashboard(display_frame, gesture, mode, cpu, ram, disk, volume, muted, fps, logs, task_status, task_detail):
    t = time.time()
    
    # 1. TOP HEADER
    # Dividing line
    cv2.line(display_frame, (0, 60), (1280, 60), THEME["primary"], 1, cv2.LINE_AA)
    
    # Left Text
    cv2.putText(display_frame, APP_NAME, (20, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.8, THEME["primary_bright"], 2, cv2.LINE_AA)
    cv2.putText(display_frame, APP_VERSION, (128, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.38, THEME["primary"], 1, cv2.LINE_AA)
    cv2.putText(display_frame, APP_SUBTITLE, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.34, THEME["dim"], 1, cv2.LINE_AA)
    
    # Center Listening Waveform
    center_x = 640
    cv2.putText(display_frame, "Listening...", (center_x - 30, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.35, THEME["primary"], 1, cv2.LINE_AA)
    # Sine wave
    points = []
    for dx in range(-120, 120, 2):
        x = center_x + dx
        y = int(32 + Math_sine_wave(dx, t))
        points.append((x, y))
    for i in range(len(points) - 1):
        cv2.line(display_frame, points[i], points[i+1], THEME["primary"], 1, cv2.LINE_AA)
        
    # Right Clock & Date
    now_str = time.strftime("%I:%M:%S %p")
    date_str = time.strftime("%A, %d %B %Y")
    cv2.putText(display_frame, now_str, (1020, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.55, THEME["primary_bright"], 2, cv2.LINE_AA)
    cv2.putText(display_frame, date_str, (1020, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.34, THEME["dim"], 1, cv2.LINE_AA)
    
    # Power Button
    p_center = (1238, 32)
    cv2.circle(display_frame, p_center, 12, THEME["primary"], 1, cv2.LINE_AA)
    cv2.ellipse(display_frame, p_center, (16, 16), 0, (t * 80) % 360, ((t * 80) % 360) + 270, THEME["primary_bright"], 1, cv2.LINE_AA)
    cv2.circle(display_frame, p_center, 4, THEME["success"] if is_port_connected() else THEME["primary"], -1, cv2.LINE_AA)
    
    # 2. LEFT SIDEBAR PANELS
    # Panel 1: SYSTEM OVERVIEW (y: 70 to 200)
    draw_panel_border(display_frame, (15, 70), (295, 200), "SYSTEM OVERVIEW")
    
    # CPU, RAM, Disk Dials
    dials = [
        ("CPU", cpu, 60),
        ("RAM", ram, 155),
        ("DISK", disk, 250)
    ]
    for label, val, cx in dials:
        cy = 145
        r = 24
        # Bg circle
        cv2.circle(display_frame, (cx, cy), r, (60, 45, 15), 3, cv2.LINE_AA)
        # Progress Arc
        cv2.ellipse(display_frame, (cx, cy), (r, r), -90, 0, int(360 * val / 100), THEME["primary_bright"], 3, cv2.LINE_AA)
        # Value Text
        cv2.putText(display_frame, f"{int(val)}%", (cx - 16, cy + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.35, THEME["text"], 1, cv2.LINE_AA)
        # Label below
        cv2.putText(display_frame, label, (cx - 12, cy + 42), cv2.FONT_HERSHEY_SIMPLEX, 0.35, THEME["dim"], 1, cv2.LINE_AA)

    # Panel 2: VOICE STATUS (y: 215 to 305)
    draw_panel_border(display_frame, (15, 215), (295, 305), "VOICE STATUS")
    # Sine wave animation inside Voice Status
    for layer in range(2):
        v_points = []
        for lx in range(30, 280, 3):
            ly = int(260 + math.sin(lx * (0.04 + layer*0.01) + t*5) * (10 - layer*4))
            v_points.append((lx, ly))
        color = THEME["primary"] if layer == 0 else THEME["dim"]
        for i in range(len(v_points) - 1):
            cv2.line(display_frame, v_points[i], v_points[i+1], color, 1, cv2.LINE_AA)
    # Green pulse active dot
    cv2.circle(display_frame, (35, 232), 4, THEME["success"], -1, cv2.LINE_AA)
    cv2.putText(display_frame, "Active", (46, 236), cv2.FONT_HERSHEY_SIMPLEX, 0.35, THEME["dim"], 1, cv2.LINE_AA)

    # Panel 3: ASSISTANT STATUS (y: 320 to 455)
    draw_panel_border(display_frame, (15, 320), (295, 455), "ASSISTANT STATUS")
    ac_center = (155, 395)
    # Dashed rotating rings
    cv2.ellipse(display_frame, ac_center, (35, 35), 0, (t * -90) % 360, ((t * -90) % 360) + 120, THEME["primary"], 1, cv2.LINE_AA)
    cv2.ellipse(display_frame, ac_center, (35, 35), 0, ((t * -90) % 360) + 180, ((t * -90) % 360) + 300, THEME["primary"], 1, cv2.LINE_AA)
    cv2.ellipse(display_frame, ac_center, (26, 26), 0, (t * 140) % 360, ((t * 140) % 360) + 260, THEME["accent"], 1, cv2.LINE_AA)
    cv2.circle(display_frame, ac_center, 18, THEME["primary"], 1, cv2.LINE_AA)
    cv2.putText(display_frame, "JAVIS", (ac_center[0] - 20, ac_center[1] - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.38, THEME["primary_bright"], 1, cv2.LINE_AA)
    cv2.putText(display_frame, "ONLINE", (ac_center[0] - 22, ac_center[1] + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.32, THEME["primary"], 1, cv2.LINE_AA)

    # Panel 4: QUICK ACCESS (y: 470 to 595)
    draw_panel_border(display_frame, (15, 470), (295, 595), "QUICK ACCESS")
    quick_items = ["Browser", "Code Editor", "Terminal", "Settings"]
    for idx, item in enumerate(quick_items):
        iy = 506 + idx * 26
        # Draw small boxes
        cv2.rectangle(display_frame, (30, iy - 12), (280, iy + 10), (55, 35, 10), -1)
        cv2.rectangle(display_frame, (30, iy - 12), (280, iy + 10), THEME["primary"], 1, cv2.LINE_AA)
        cv2.putText(display_frame, item, (42, iy + 2), cv2.FONT_HERSHEY_SIMPLEX, 0.36, THEME["text"], 1, cv2.LINE_AA)
        cv2.circle(display_frame, (265, iy - 1), 3, THEME["primary"], -1, cv2.LINE_AA)

    # 3. RIGHT SIDEBAR PANEL: GESTURE COMMANDS (y: 70 to 595)
    draw_panel_border(display_frame, (985, 70), (1265, 595), "GESTURE COMMANDS")
    gestures_list = [
        ("MOVE CURSOR", "Point index finger", "POINT"),
        ("LEFT CLICK", "Pinch (Thumb + Index)", "PINCH"),
        ("RIGHT CLICK", "Pinch (Thumb + Middle)", "PINCH_MIDDLE"),
        ("VOLUME UP/DOWN", "Two fingers up/down", "TWO_FINGER"),
        ("SCROLL VIEW", "Three fingers up/down", "THREE_FINGER"),
        ("PLAY / PAUSE", "Make a fist", "FIST"),
        ("SKIP TRACK", "Open palm swipe left/right", "OPEN_PALM")
    ]
    for idx, (cmd_title, cmd_desc, g_name) in enumerate(gestures_list):
        iy = 125 + idx * 68
        is_active = (g_name == gesture)
        
        # Highlight Background if active
        if is_active:
            overlay = display_frame.copy()
            cv2.rectangle(overlay, (995, iy - 24), (1255, iy + 36), THEME["primary"], -1)
            _overlay_alpha(display_frame, overlay, 0.22)
            cv2.rectangle(display_frame, (995, iy - 24), (1255, iy + 36), THEME["primary"], 1, cv2.LINE_AA)
            color_title = THEME["primary_bright"]
            color_desc = THEME["text"]
        else:
            cv2.rectangle(display_frame, (995, iy - 24), (1255, iy + 36), (40, 25, 8), -1)
            cv2.rectangle(display_frame, (995, iy - 24), (1255, iy + 36), (60, 40, 15), 1, cv2.LINE_AA)
            color_title = THEME["text"]
            color_desc = THEME["dim"]
            
        # Draw dynamic status dot
        dot_color = THEME["success"] if is_active else THEME["dim"]
        cv2.circle(display_frame, (1012, iy + 6), 4, dot_color, -1, cv2.LINE_AA)
        
        cv2.putText(display_frame, cmd_title, (1026, iy + 2), cv2.FONT_HERSHEY_SIMPLEX, 0.38, color_title, 1, cv2.LINE_AA)
        cv2.putText(display_frame, cmd_desc, (1026, iy + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.32, color_desc, 1, cv2.LINE_AA)

    # 4. BOTTOM PANEL
    # Panel 1: VOICE PROMPT (y: 610 to 665)
    draw_panel_border(display_frame, (15, 610), (295, 665))
    # Mic icon
    mic_center = (40, 638)
    cv2.circle(display_frame, mic_center, 6, THEME["primary_bright"], -1, cv2.LINE_AA)
    cv2.line(display_frame, (mic_center[0], mic_center[1]+6), (mic_center[0], mic_center[1]+12), THEME["primary"], 2, cv2.LINE_AA)
    cv2.line(display_frame, (mic_center[0]-8, mic_center[1]+12), (mic_center[0]+8, mic_center[1]+12), THEME["primary"], 2, cv2.LINE_AA)
    
    cv2.putText(display_frame, "Say \"Hello Jarvis\"", (65, 630), cv2.FONT_HERSHEY_SIMPLEX, 0.38, THEME["primary_bright"], 1, cv2.LINE_AA)
    cv2.putText(display_frame, "to activate voice command", (65, 648), cv2.FONT_HERSHEY_SIMPLEX, 0.32, THEME["dim"], 1, cv2.LINE_AA)

    # Panel 2: ACTIVITY LOG (y: 455 to 665, centered horizontal)
    draw_panel_border(display_frame, (310, 455), (970, 665), "ACTIVITY LOG")
    # Display lines of logs
    for idx, log in enumerate(list(logs)[-5:]):  # Display last 5 logs
        ly = 502 + idx * 30
        cv2.putText(display_frame, log, (330, ly), cv2.FONT_HERSHEY_SIMPLEX, 0.36, THEME["primary"], 1, cv2.LINE_AA)

    # Panel 3: CURRENT TASK (y: 610 to 665)
    draw_panel_border(display_frame, (985, 610), (1265, 665), "CURRENT TASK")
    # Radar Sweep icon
    r_center = (1020, 638)
    cv2.circle(display_frame, r_center, 14, THEME["primary"], 1, cv2.LINE_AA)
    r_angle = math.radians((t * 120) % 360)
    rx = int(r_center[0] + 14 * math.cos(r_angle))
    ry = int(r_center[1] + 14 * math.sin(r_angle))
    cv2.line(display_frame, r_center, (rx, ry), THEME["primary_bright"], 2, cv2.LINE_AA)
    
    cv2.putText(display_frame, task_status, (1048, 631), cv2.FONT_HERSHEY_SIMPLEX, 0.38, THEME["primary_bright"], 1, cv2.LINE_AA)
    cv2.putText(display_frame, task_detail, (1048, 649), cv2.FONT_HERSHEY_SIMPLEX, 0.32, THEME["dim"], 1, cv2.LINE_AA)

    # 5. FOOTER NAVIGATION
    cv2.line(display_frame, (0, 678), (1280, 678), THEME["dim"], 1, cv2.LINE_AA)
    nav_tabs = ["DASHBOARD", "APPS", "FILES", "MEDIA", "SETTINGS"]
    for idx, tab in enumerate(nav_tabs):
        tx = 100 + idx * 180
        cv2.putText(display_frame, tab, (tx, 706), cv2.FONT_HERSHEY_SIMPLEX, 0.42, THEME["primary_bright"] if idx == 0 else THEME["dim"], 1, cv2.LINE_AA)
        if idx == 0:  # Dashboard active underline notch
            cv2.line(display_frame, (tx - 10, 715), (tx + 100, 715), THEME["primary"], 2, cv2.LINE_AA)
    
    # Power off plug logo in footer
    cv2.putText(display_frame, "[ POWER ]", (1160, 706), cv2.FONT_HERSHEY_SIMPLEX, 0.4, THEME["danger"], 1, cv2.LINE_AA)

    # Add overlay telemetry text info
    cv2.putText(display_frame, f"FPS: {fps:.0f}", (315, 452), cv2.FONT_HERSHEY_SIMPLEX, 0.35, THEME["primary_bright"], 1, cv2.LINE_AA)


# -------------------------------------------------------------- Wave generator helper
def Math_sine_wave(dx, time_val):
    return math.sin(dx * 0.05 + time_val * 6) * 6 * math.sin(dx * 0.006)


# ------------------------------------------------------------- Connection dummy helper
def is_port_connected():
    return True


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
