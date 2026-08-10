"""THANUSHIKA'S J.A.R.V.I.S. -- hand gesture control for macOS.

Point   -> move cursor
Pinch   -> click / drag
Fist    -> mute toggle
2-finger + vertical move -> volume up/down
Open palm + horizontal swipe -> next/prev track

Press 'q' in the video window to quit.
"""
import time
import cv2

from modules.hand_tracker import HandTracker
from modules.gestures import GestureEngine, GESTURE_NAMES
from modules import mac_control as mac
from modules import hud

CAM_INDEX = 0
USER_NAME = "THANUSHIKA"
WINDOW_NAME = hud.APP_NAME


def main():
    cap = cv2.VideoCapture(CAM_INDEX)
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

    volume = mac.get_volume()
    muted = False
    mode = "IDLE"
    prev_time = time.time()

    print(f"{hud.APP_NAME} running. Press 'q' in the video window to quit.")

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        hands = tracker.process(rgb)
        hand = hands[0] if hands else None

        events = engine.update(hand)
        gesture = events["gesture"]

        if events["cursor_pos"]:
            nx, ny = events["cursor_pos"]
            mac.move_cursor(nx, ny)
            trail.add((int(nx * w), int(ny * h)))
            mode = "CURSOR"
        else:
            trail.clear()

        # Dwell click logic
        if events["dwell_progress"] > 0.0:
            mode = f"CLICKING {int(events['dwell_progress'] * 100)}%"

        if events["dwell_click"]:
            mac.mouse_click()
            mode = "CLICK"

        if events["pinch_down"]:
            mac.mouse_down()
            mode = "DRAG"
        if events["pinch_up"]:
            mac.mouse_up()
            mode = "CURSOR"

        if events["mute_toggle"]:
            muted = mac.toggle_mute()
            mode = "MUTE"

        if events["volume_delta"]:
            volume = mac.adjust_volume(int(events["volume_delta"] * 40))
            mode = "VOLUME"

        if events["media"] == "next":
            mac.media_next()
            mode = "MEDIA NEXT"
        elif events["media"] == "prev":
            mac.media_prev()
            mode = "MEDIA PREV"

        if hand is None:
            mode = "IDLE"

        if hand:
            pts_px = [(int(x * w), int(y * h)) for x, y, _ in hand["landmarks"]]
            hud.draw_skeleton(frame, pts_px)
            hud.draw_reticle(frame, pts_px[8], dwell_progress=events["dwell_progress"])

        trail.draw(frame)
        hud.draw_vignette(frame)
        hud.draw_scanlines(frame)
        hud.draw_corner_brackets(frame)
        hud.draw_radar(frame, (w - 60, h - 60))
        hud.draw_telemetry(frame, hand)

        now = time.time()
        fps = 1 / max(1e-6, now - prev_time)
        prev_time = now
        hud.draw_hud_panel(frame, GESTURE_NAMES.get(gesture, gesture), mode, volume, muted, fps)

        cv2.imshow(WINDOW_NAME, frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    tracker.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
