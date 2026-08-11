"""Virtual keyboard overlay for J.A.R.V.I.S. gesture control.

Coordinates are configured for a 960x540 camera frame.
Freezes the macOS system cursor when interacting with the keyboard.
"""
import time
import cv2
import numpy as np
import pyautogui
from modules.hud import THEME, _overlay_alpha


class VirtualKeyboard:
    def __init__(self):
        self.visible = False
        self.typed_text = ""
        
        # "SHOW KEYBOARD" button (when hidden)
        self.show_btn = {
            "x": 380,
            "y": 485,
            "w": 200,
            "h": 40,
            "label": "SHOW KEYBOARD"
        }
        
        # Text Preview Area
        self.preview_area = {
            "x": 80,
            "y": 285,
            "w": 800,
            "h": 36
        }

        # Keyboard layout structure: (char, x, y, width, height)
        # All rows start at y offsets, using 45px row heights
        self.keys = []
        
        # Row 1: Q-P (10 keys)
        for i, char in enumerate("QWERTYUIOP"):
            self.keys.append((char, 80 + i * 80, 330, 80, 45))
            
        # Row 2: A-L (9 keys)
        for i, char in enumerate("ASDFGHJKL"):
            self.keys.append((char, 120 + i * 80, 375, 80, 45))
            
        # Row 3: Z-M (7 keys) + BACK (width 160)
        for i, char in enumerate("ZXCVBNM"):
            self.keys.append((char, 120 + i * 80, 420, 80, 45))
        self.keys.append(("BACK", 680, 420, 160, 45))
        
        # Row 4: CLOSE (160), SPACE (480), CLEAR (160)
        self.keys.append(("CLOSE", 80, 465, 160, 45))
        self.keys.append(("SPACE", 240, 465, 480, 45))
        self.keys.append(("CLEAR", 720, 465, 160, 45))

        self.last_click_time = 0.0
        self.click_cooldown = 0.4  # seconds cooldown between typing triggers
        self.active_key_flash = None
        self.flash_expiry = 0.0

    def is_in_keyboard_area(self, px_x, px_y):
        """Returns True if the cursor is within the active keyboard boundaries."""
        if self.visible:
            # Covers from text preview top to keyboard bottom
            return (80 <= px_x <= 880) and (self.preview_area["y"] <= px_y <= 515)
        else:
            # Check the "SHOW KEYBOARD" button bounds
            btn = self.show_btn
            return (btn["x"] <= px_x <= btn["x"] + btn["w"]) and (btn["y"] <= px_y <= btn["y"] + btn["h"])

    def get_hovered_key(self, px_x, px_y):
        """Returns the key tuple (char, x, y, w, h) that the cursor is hovering over."""
        if not self.visible:
            # Check if hovering over "SHOW KEYBOARD" button
            btn = self.show_btn
            if (btn["x"] <= px_x <= btn["x"] + btn["w"]) and (btn["y"] <= px_y <= btn["y"] + btn["h"]):
                return ("SHOW_KEYBOARD", btn["x"], btn["y"], btn["w"], btn["h"])
            return None

        # Check QWERTY keys
        for key in self.keys:
            char, x, y, w, h = key
            # Apply padding bounds matching drawn boxes
            if (x + 4 <= px_x <= x + w - 4) and (y + 4 <= px_y <= y + h - 4):
                return key
        return None

    def trigger_key(self, key_label):
        """Executes the action associated with the clicked key."""
        now = time.time()
        if now - self.last_click_time < self.click_cooldown:
            return False

        self.last_click_time = now
        self.active_key_flash = key_label
        self.flash_expiry = now + 0.15

        if key_label == "SHOW_KEYBOARD":
            self.visible = True
        elif key_label == "CLOSE":
            self.visible = False
        elif key_label == "CLEAR":
            self.typed_text = ""
        elif key_label == "BACK":
            self.typed_text = self.typed_text[:-1]
            pyautogui.press("backspace")
        elif key_label == "SPACE":
            self.typed_text += " "
            pyautogui.press("space")
        else:
            # Normal character
            char_to_write = key_label.lower()
            self.typed_text += char_to_write
            pyautogui.write(char_to_write)
        return True

    def draw(self, frame, cursor_px, dwell_progress=0.0):
        """Renders the virtual keyboard or show button overlay on the BGR frame."""
        t = time.time()
        h, w = frame.shape[:2]
        cx, cy = cursor_px if cursor_px else (-1, -1)
        hovered = self.get_hovered_key(cx, cy)

        # Draw "SHOW KEYBOARD" button if hidden
        if not self.visible:
            btn = self.show_btn
            overlay = frame.copy()
            # Draw button background
            cv2.rectangle(overlay, (btn["x"], btn["y"]), (btn["x"] + btn["w"], btn["y"] + btn["h"]), THEME["bg_panel"], -1)
            _overlay_alpha(frame, overlay, 0.6)
            
            # Draw border
            is_hovered = (hovered and hovered[0] == "SHOW_KEYBOARD")
            color = THEME["accent"] if is_hovered else THEME["primary"]
            cv2.rectangle(frame, (btn["x"], btn["y"]), (btn["x"] + btn["w"], btn["y"] + btn["h"]), color, 1, cv2.LINE_AA)
            
            # Text
            text_size = cv2.getTextSize(btn["label"], cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)[0]
            tx = btn["x"] + (btn["w"] - text_size[0]) // 2
            ty = btn["y"] + (btn["h"] + text_size[1]) // 2
            cv2.putText(frame, btn["label"], (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.45, THEME["text"], 1, cv2.LINE_AA)
            
            # Show dwell progress on the button
            if is_hovered and dwell_progress > 0.0:
                cv2.rectangle(frame, (btn["x"], btn["y"] + btn["h"] - 3), 
                              (btn["x"] + int(btn["w"] * dwell_progress), btn["y"] + btn["h"]), THEME["accent"], -1)
            return

        # ---- Keyboard Panel Overlay (Background & Border) ----
        panel_y = self.preview_area["y"]
        panel_h = 515 - panel_y
        overlay = frame.copy()
        cv2.rectangle(overlay, (80, panel_y), (880, panel_y + panel_h), THEME["bg_panel"], -1)
        _overlay_alpha(frame, overlay, 0.75)
        cv2.rectangle(frame, (80, panel_y), (880, panel_y + panel_h), THEME["primary"], 1, cv2.LINE_AA)

        # ---- Text Preview Area ----
        pa = self.preview_area
        cv2.rectangle(frame, (pa["x"], pa["y"]), (pa["x"] + pa["w"], pa["y"] + pa["h"]), THEME["dim"], 1, cv2.LINE_AA)
        cv2.putText(frame, "TYPED: " + self.typed_text[-55:], (pa["x"] + 12, pa["y"] + 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.48, THEME["text"], 1, cv2.LINE_AA)

        # Draw a blinking caret in the preview area
        if int(t * 2) % 2 == 0:
            text_w = cv2.getTextSize("TYPED: " + self.typed_text[-55:], cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)[0][0]
            cx_caret = pa["x"] + 14 + text_w
            cv2.line(frame, (cx_caret, pa["y"] + 8), (cx_caret, pa["y"] + pa["h"] - 8), THEME["primary_bright"], 2)

        # ---- Keys ----
        for key in self.keys:
            char, x, y, kw, kh = key
            kx, ky = x + 4, y + 4
            kw_box, kh_box = kw - 8, kh - 8
            
            is_hovered = (hovered and hovered[0] == char)
            is_flashing = (self.active_key_flash == char and t < self.flash_expiry)
            
            # Key background / glow
            if is_flashing:
                # Key clicked state
                key_bg = frame.copy()
                cv2.rectangle(key_bg, (kx, ky), (kx + kw_box, ky + kh_box), THEME["primary_bright"], -1)
                _overlay_alpha(frame, key_bg, 0.6)
                border_color = THEME["primary_bright"]
            elif is_hovered:
                # Hover state
                key_bg = frame.copy()
                cv2.rectangle(key_bg, (kx, ky), (kx + kw_box, ky + kh_box), THEME["accent"], -1)
                _overlay_alpha(frame, key_bg, 0.3)
                border_color = THEME["accent"]
            else:
                # Normal state
                border_color = THEME["dim"]

            # Draw key outline
            cv2.rectangle(frame, (kx, ky), (kx + kw_box, ky + kh_box), border_color, 1, cv2.LINE_AA)

            # Key label text
            font_scale = 0.38 if len(char) > 1 else 0.46
            text_size = cv2.getTextSize(char, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)[0]
            tx = kx + (kw_box - text_size[0]) // 2
            ty = ky + (kh_box + text_size[1]) // 2
            
            label_color = THEME["primary_bright"] if (is_hovered or is_flashing) else THEME["text"]
            cv2.putText(frame, char, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, font_scale, label_color, 1, cv2.LINE_AA)

            # Dwell progress on hovered key
            if is_hovered and dwell_progress > 0.0:
                cv2.rectangle(frame, (kx, ky + kh_box - 3), 
                              (kx + int(kw_box * dwell_progress), ky + kh_box), THEME["accent"], -1)
