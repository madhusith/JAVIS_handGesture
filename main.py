"""JAVIS -- Native HUD Hand Gesture Control for macOS.

Point        -> Move cursor
Pinch (I)    -> Click / drag
Pinch (M)    -> Right click
3-finger     -> Scroll vertical
2-finger     -> Adjust volume
Open palm    -> Media playback control
Fist         -> Mute toggle

Displays a native OpenCV desktop dashboard (1280x720) with active system monitoring.
"""
import time
import collections
import cv2
import numpy as np
import psutil
import pyautogui

from modules.hand_tracker import HandTracker
from modules.gestures import GestureEngine, GESTURE_NAMES
from modules import mac_control as mac
from modules import hud
from modules.keyboard import VirtualKeyboard

CAM_INDEX = 0
USER_NAME = "THANUSHIKA"
WINDOW_NAME = hud.APP_NAME


def main():
    cap = cv2.VideoCapture(CAM_INDEX)
    # Camera capture resolution
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)

    if not cap.isOpened():
        print("Could not open webcam. Check macOS Camera permission for your terminal/Python.")
        return

    if not hud.run_boot_sequence(cap, WINDOW_NAME, user_name=USER_NAME):
        cap.release()
        cv2.destroyAllWindows()
        return

    tracker = HandTracker(max_hands=1)
    engine = GestureEngine()
    trail = hud.ParticleTrail()
    keyboard = VirtualKeyboard()

    # System status variables
    volume = mac.get_volume()
    muted = mac.is_muted()
    mode = "IDLE"
    prev_time = time.time()
    pinch_captured = False

    # Stats monitoring variables (non-blocking updates every 1.2s)
    cpu, ram, disk = 0.0, 0.0, 0.0
    last_sys_time = 0.0

    # Scrolling activity logs
    logs = collections.deque(maxlen=6)
    logs.append(f"[{time.strftime('%H:%M:%S')}] J.A.R.V.I.S. Core Online.")
    logs.append(f"[{time.strftime('%H:%M:%S')}] Neural Link Established.")
    logs.append(f"[{time.strftime('%H:%M:%S')}] Optical Tracker Ready.")

    print(f"{hud.APP_NAME} running. Press 'q' in the video window to quit.")

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]  # Should be 540, 960
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        hands = tracker.process(rgb)
        hand = hands[0] if hands else None

        pts_px = None
        index_px = None
        if hand:
            pts_px = [(int(x * w), int(y * h)) for x, y, _ in hand["landmarks"]]
            index_px = pts_px[8]

        events = engine.update(hand)
        gesture = events["gesture"]

        # Keyboard area hit testing and interaction
        in_kbd = False
        if index_px is not None:
            in_kbd = keyboard.is_in_keyboard_area(index_px[0], index_px[1])

        if in_kbd:
            # Freeze macOS cursor, but add particle trail locally on virtual keyboard
            if events["cursor_pos"]:
                nx, ny = events["cursor_pos"]
                trail.add((int(nx * w), int(ny * h)))
                mode = "KEYBOARD"
            else:
                trail.clear()

            # Handle clicks on the virtual keyboard
            hovered = keyboard.get_hovered_key(index_px[0], index_px[1])
            if hovered:
                key_char = hovered[0]
                if events["dwell_click"]:
                    if keyboard.trigger_key(key_char):
                        mode = f"KEY {key_char}"
                        logs.append(f"[{time.strftime('%H:%M:%S')}] KEYBOARD: {key_char}")
                    events["dwell_click"] = False

                if events["pinch_down"]:
                    if keyboard.trigger_key(key_char):
                        mode = f"KEY {key_char}"
                        logs.append(f"[{time.strftime('%H:%M:%S')}] KEYBOARD: {key_char}")
                    pinch_captured = True
                    events["pinch_down"] = False

            # Suppress normal mouse events if pinch was consumed by keyboard
            if pinch_captured:
                events["pinch_held"] = False
                if events["pinch_up"]:
                    pinch_captured = False
                    events["pinch_up"] = False
        else:
            pinch_captured = False

            # Normal cursor movement
            if events["cursor_pos"]:
                nx, ny = events["cursor_pos"]
                mac.move_cursor(nx, ny)
                trail.add((int(nx * w), int(ny * h)))
                mode = "CURSOR"
            else:
                trail.clear()

        # Dwell click logic
        if events["dwell_progress"] > 0.0:
            if in_kbd:
                hovered = keyboard.get_hovered_key(index_px[0], index_px[1]) if index_px else None
                key_name = hovered[0] if hovered else "KEY"
                mode = f"SELECTING {key_name} {int(events['dwell_progress'] * 100)}%"
            else:
                mode = f"CLICKING {int(events['dwell_progress'] * 100)}%"

        if events["dwell_click"]:
            mac.mouse_click()
            mode = "CLICK"
            logs.append(f"[{time.strftime('%H:%M:%S')}] Executed Dwell Click.")

        # Drag & Click (Left)
        if events["pinch_down"]:
            mac.mouse_down()
            mode = "DRAG"
            logs.append(f"[{time.strftime('%H:%M:%S')}] Left Mouse Down.")
        if events["pinch_up"]:
            mac.mouse_up()
            mode = "CURSOR"
            logs.append(f"[{time.strftime('%H:%M:%S')}] Left Mouse Up.")

        # Click (Right)
        if events.get("pinch_middle_down"):
            pyautogui.rightClick()
            mode = "RIGHT CLICK"
            logs.append(f"[{time.strftime('%H:%M:%S')}] Executed Right Click.")

        # Scroll (Three fingers vertical movement)
        if events.get("scroll_delta"):
            delta = events["scroll_delta"]
            pyautogui.scroll(int(delta * 12))
            mode = "SCROLL"
            logs.append(f"[{time.strftime('%H:%M:%S')}] Scrolled {'Up' if delta > 0 else 'Down'}.")

        # Mute toggle
        if events["mute_toggle"]:
            muted = mac.toggle_mute()
            mode = "MUTE"
            logs.append(f"[{time.strftime('%H:%M:%S')}] Mute {'Activated' if muted else 'Deactivated'}.")

        # Volume control
        if events["volume_delta"]:
            volume = mac.adjust_volume(int(events["volume_delta"] * 40))
            mode = "VOLUME"
            logs.append(f"[{time.strftime('%H:%M:%S')}] Volume Adjusted to {volume}%.")

        # Media controls
        if events["media"] == "next":
            mac.media_next()
            mode = "MEDIA NEXT"
            logs.append(f"[{time.strftime('%H:%M:%S')}] Media: Skipped Next.")
        elif events["media"] == "prev":
            mac.media_prev()
            mode = "MEDIA PREV"
            logs.append(f"[{time.strftime('%H:%M:%S')}] Media: Skipped Previous.")

        if hand is None:
            mode = "IDLE"
            mac.release_mouse()
            pinch_captured = False

        # --- Draw raw camera frame layers (webcam frame size is 960x540) ---
        if hand:
            hud.draw_skeleton(frame, pts_px)
            hud.draw_reticle(frame, pts_px[8], dwell_progress=events["dwell_progress"])

        trail.draw(frame)
        keyboard.draw(frame, index_px, dwell_progress=events["dwell_progress"])
        hud.draw_vignette(frame)
        hud.draw_scanlines(frame)

        # --- Resize camera feed and compose it into a larger 1280x720 desktop frame ---
        display_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        
        # Center slot: y=70 to 440 (height=370), x=310 to 970 (width=660)
        feed_resized = cv2.resize(frame, (660, 370))
        display_frame[70:440, 310:970] = feed_resized

        # Draw centered feed bounds
        cv2.rectangle(display_frame, (310, 70), (970, 440), hud.THEME["primary"], 1, cv2.LINE_AA)
        
        # Draw camera corner brackets around center slot
        hud.draw_corner_brackets(display_frame, length=24, margin=20)

        # --- Non-blocking system telemetry monitoring ---
        now_time = time.time()
        if now_time - last_sys_time > 1.2:
            cpu = psutil.cpu_percent()
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("/").percent
            last_sys_time = now_time

        fps = 1 / max(1e-6, now_time - prev_time)
        prev_time = now_time

        # Translate state to human readable task info
        task_status = "Standby"
        task_detail = "Awaiting hand gesture"
        if mode == "CURSOR":
            task_status = "NAVIGATION"
            task_detail = "Cursor active"
        elif mode == "DRAG":
            task_status = "INTERACTING"
            task_detail = "Dragging / selecting items"
        elif mode == "RIGHT CLICK":
            task_status = "INTERACTING"
            task_detail = "Context menu click"
        elif mode == "SCROLL":
            task_status = "NAVIGATING"
            task_detail = "Scrolling content view"
        elif mode == "VOLUME":
            task_status = "VOL CONTROL"
            task_detail = f"System volume: {volume}%"
        elif mode == "MUTE":
            task_status = "MUTING"
            task_detail = "Toggle audio playback"
        elif mode.startswith("KEY"):
            task_status = "TYPING"
            task_detail = "Virtual keyboard typing"

        # --- Compose J.A.R.V.I.S. Sci-Fi HUD Dashboard panels ---
        hud.draw_dashboard(
            display_frame,
            gesture=GESTURE_NAMES.get(gesture, gesture),
            mode=mode,
            cpu=cpu,
            ram=ram,
            disk=disk,
            volume=volume,
            muted=muted,
            fps=fps,
            logs=logs,
            task_status=task_status,
            task_detail=task_detail
        )

        cv2.imshow(WINDOW_NAME, display_frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    tracker.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
