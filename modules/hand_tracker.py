"""Thin wrapper around MediaPipe Hands.

Keeping this isolated means the rest of the app never touches the MediaPipe
API directly -- if you ever swap in a different hand-tracking backend
(e.g. a custom-trained model), only this file changes.
"""
import mediapipe as mp


class HandTracker:
    def __init__(self, max_hands=1, detection_confidence=0.7, tracking_confidence=0.6):
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=max_hands,
            min_detection_confidence=detection_confidence,
            min_tracking_confidence=tracking_confidence,
        )

    def process(self, frame_rgb):
        """Run detection on an RGB frame.

        Returns a list of hands, each a dict:
            {
                "landmarks": [(x, y, z), ...]  # 21 points, normalized 0-1
                "handedness": "Left" | "Right"
            }
        """
        results = self.hands.process(frame_rgb)
        hands_out = []
        if results.multi_hand_landmarks:
            for hand_landmarks, handedness in zip(
                results.multi_hand_landmarks, results.multi_handedness
            ):
                label = handedness.classification[0].label
                points = [(lm.x, lm.y, lm.z) for lm in hand_landmarks.landmark]
                hands_out.append({"landmarks": points, "handedness": label})
        return hands_out

    def close(self):
        self.hands.close()
