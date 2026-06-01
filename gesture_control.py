import cv2
import mediapipe as mp
import pyautogui
import numpy as np
import math
import platform
import subprocess
from collections import deque




HAS_PYCAW = False


class GestureController:
    def __init__(self):
        # Initialize MediaPipe Hands
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            model_complexity=1,
            min_detection_confidence=0.75,
            min_tracking_confidence=0.60,
            max_num_hands=1
        )
        self.mp_draw = mp.solutions.drawing_utils
        
        # Confirmation Gate settings
        self.N_FRAMES = 8
        self.COOLDOWN_FRAMES = 30
        
        self.history = deque(maxlen=self.N_FRAMES)
        self.cooldown_counter = 0
        self.last_action = "None"
        
        # Disable pyautogui failsafe to prevent crashes near screen edges
        pyautogui.FAILSAFE = False

    def preprocess_clahe(self, frame):
        """Apply CLAHE to the luminance channel for low-light robustness."""
        ycrcb = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)
        y, cr, cb = cv2.split(ycrcb)
        
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        y_eq = clahe.apply(y)
        
        ycrcb_eq = cv2.merge((y_eq, cr, cb))
        bgr_eq = cv2.cvtColor(ycrcb_eq, cv2.COLOR_YCrCb2BGR)
        return bgr_eq

    def execute_action(self, gesture):
        """Dispatch OS actions based on the confirmed gesture."""
        if gesture == "Open Palm":
            self.volume_control("up")
            self.last_action = "Volume Up"
        elif gesture == "Closed Fist":
            self.volume_control("down")
            self.last_action = "Volume Down"
        elif gesture == "Index Point":
            pyautogui.scroll(300)
            self.last_action = "Scroll Up"
        elif gesture == "V-Sign":
            pyautogui.scroll(-300)
            self.last_action = "Scroll Down"
        elif gesture == "Pinch":
            pyautogui.press('playpause')
            self.last_action = "Play/Pause"
        elif gesture == "Thumbs Up":
            pyautogui.hotkey('alt', 'f4')
            self.last_action = "Close Window"

    def volume_control(self, direction):
        """Cross-platform OS abstraction for volume control."""
        sys_plat = platform.system()
        if sys_plat == "Windows":
            if HAS_PYCAW:
                current_vol = volume.GetMasterVolumeLevelScalar()
                if direction == "up":
                    volume.SetMasterVolumeLevelScalar(min(1.0, current_vol + 0.05), None)
                else:
                    volume.SetMasterVolumeLevelScalar(max(0.0, current_vol - 0.05), None)
            else:
                pyautogui.press('volumeup' if direction == "up" else 'volumedown')
        elif sys_plat == "Darwin":
            if direction == "up":
                subprocess.call(['osascript', '-e', 'set volume output volume (output volume of (get volume settings) + 5)'])
            else:
                subprocess.call(['osascript', '-e', 'set volume output volume (output volume of (get volume settings) - 5)'])
        elif sys_plat == "Linux":
            if direction == "up":
                subprocess.call(['amixer', '-D', 'pulse', 'sset', 'Master', '5%+'])
            else:
                subprocess.call(['amixer', '-D', 'pulse', 'sset', 'Master', '5%-'])

    def run(self):
        # 1) Frame capture
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        print("Starting Gesture-Controlled PC Interface...")
        print("Press 'ESC' to exit.")
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
                
            frame = cv2.flip(frame, 1)
            display_frame = frame.copy()
            
            # 2) Preprocessing
            processed_frame = self.preprocess_clahe(frame)
            rgb_frame = cv2.cvtColor(processed_frame, cv2.COLOR_BGR2RGB)
            
            # 3) Hand detection
            results = self.hands.process(rgb_frame)
            
            detected_gesture = None
            
            if results.multi_hand_landmarks:
                for hand_landmarks in results.multi_hand_landmarks:
                    # 8) HUD rendering - Skeleton
                    self.mp_draw.draw_landmarks(display_frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)
                    
                    lm = hand_landmarks.landmark
                    
                    # 4) Feature extraction
                    index_ext = lm[8].y < lm[5].y
                    middle_ext = lm[12].y < lm[9].y
                    ring_ext = lm[16].y < lm[13].y
                    pinky_ext = lm[20].y < lm[17].y
                    
                    thumb_up = lm[4].y < lm[3].y and lm[4].y < lm[5].y
                    
                    pinch_dist = math.hypot(lm[4].x - lm[8].x, lm[4].y - lm[8].y)
                    palm_size = math.hypot(lm[0].x - lm[9].x, lm[0].y - lm[9].y)
                    is_pinch = (pinch_dist / palm_size) < 0.2
                    
                    # 5) Rule-based classification
                    if is_pinch and not middle_ext and not ring_ext and not pinky_ext:
                        detected_gesture = "Pinch"
                    elif thumb_up and not index_ext and not middle_ext and not ring_ext and not pinky_ext:
                        detected_gesture = "Thumbs Up"
                    elif index_ext and middle_ext and not ring_ext and not pinky_ext:
                        detected_gesture = "V-Sign"
                    elif index_ext and not middle_ext and not ring_ext and not pinky_ext:
                        detected_gesture = "Index Point"
                    elif index_ext and middle_ext and ring_ext and pinky_ext:
                        detected_gesture = "Open Palm"
                    elif not index_ext and not middle_ext and not ring_ext and not pinky_ext:
                        detected_gesture = "Closed Fist"
                        
            # 6) Confirmation gating
            if detected_gesture:
                self.history.append(detected_gesture)
            else:
                self.history.append("None")
                
            if self.cooldown_counter > 0:
                self.cooldown_counter -= 1
                
            progress = 0
            if len(self.history) == self.N_FRAMES and self.cooldown_counter == 0:
                unique_gestures = set(self.history)
                if len(unique_gestures) == 1 and "None" not in unique_gestures:
                    confirmed_gesture = unique_gestures.pop()
                    # 7) OS action dispatch
                    self.execute_action(confirmed_gesture)
                    self.cooldown_counter = self.COOLDOWN_FRAMES
                    self.history.clear()
                else:
                    if self.history[-1] != "None":
                        progress = self.history.count(self.history[-1]) / self.N_FRAMES
            
            # 8) HUD rendering - Text overlays
            # Overlay semi-transparent background for text
            overlay = display_frame.copy()
            cv2.rectangle(overlay, (10, 10), (320, 130), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.6, display_frame, 0.4, 0, display_frame)
            
            cv2.putText(display_frame, f"Gesture: {detected_gesture if detected_gesture else 'None'}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.putText(display_frame, f"Action:  {self.last_action}", (20, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # Confirmation progress bar
            cv2.rectangle(display_frame, (20, 95), (220, 115), (100, 100, 100), -1)
            if progress > 0:
                cv2.rectangle(display_frame, (20, 95), (20 + int(200 * progress), 115), (0, 255, 255), -1)
            
            if self.cooldown_counter > 0:
                cv2.putText(display_frame, "COOLDOWN", (230, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

            cv2.imshow("Gesture-Controlled PC Interface", display_frame)
            
            if cv2.waitKey(1) & 0xFF == 27: # ESC key
                break
                
        cap.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    controller = GestureController()
    controller.run()
