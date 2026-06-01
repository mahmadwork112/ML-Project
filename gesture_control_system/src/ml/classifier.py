import os
import joblib
import numpy as np
import math
import time
import sys

# Ensure src modules can be imported
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.ml.feature_extractor import FeatureExtractor
from src.ml.cursor_stabilizer import OneEuroFilter, VelocityAdaptiveSmoother

def is_finger_extended(landmarks, tip_idx, pip_idx):
    wrist = landmarks[0]
    tip = landmarks[tip_idx]
    pip = landmarks[pip_idx]
    dist_tip = math.hypot(tip['x'] - wrist['x'], tip['y'] - wrist['y'])
    dist_pip = math.hypot(pip['x'] - wrist['x'], pip['y'] - wrist['y'])
    return dist_tip > dist_pip

class MLPipeline:
    def __init__(self, config=None):
        if config is None:
            config = {}
        self.config = config
        model_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "models")
        model_path = os.path.join(model_dir, "gesture_svm.pkl")
        self.model = None
        
        if os.path.exists(model_path):
            self.model = joblib.load(model_path)
            print(f"[ML] Loaded SVM Model successfully from {model_path}.")
        else:
            print("[ML] Warning: No trained model found. Gesture classification will be inactive.")
            
        self.velocity_smoother = VelocityAdaptiveSmoother(config)
        self.prev_raw_x = None
        self.prev_raw_y = None
        
        # Hysteresis state
        self.is_pinching_left = False
        self.is_pinching_right = False
        
        motion = config.get('motion', {})
        self.frame_reduction = motion.get('frame_reduction', 100)
        self.absolute_smoothing = motion.get('absolute_smoothing', 7.0)
        self.camera_width = motion.get('camera_width', 640)
        self.camera_height = motion.get('camera_height', 480)
        
        self.plocX = 0
        self.plocY = 0
        
        import pyautogui
        self.screen_width, self.screen_height = pyautogui.size()
        
        thresholds = config.get('thresholds', {})
        self.pinch_act = thresholds.get('pinch_activation_threshold', 0.18)
        self.pinch_rel = thresholds.get('pinch_release_threshold', 0.25)
        self.two_finger_pinch = thresholds.get('two_finger_pinch_thresh', 0.25)
        
        from collections import deque
        self.wrist_history = deque(maxlen=15)
        self.last_swipe_time = 0
        self.swipe_cooldown = 1.0  # seconds to ignore swipes after one fires
        
        # Two-hand configuration
        two_hand_cfg = config.get('two_hand', {})
        self.dominant_hand = two_hand_cfg.get('dominant_hand', 'Right')
        
    def calculate_pinch_type(self, landmarks):
        thumb = landmarks[4]
        index = landmarks[8]
        middle = landmarks[12] # middle fingertip
        wrist = landmarks[0]
        middle_mcp = landmarks[9]
        
        pinch_dist_left = math.hypot(thumb['x'] - index['x'], thumb['y'] - index['y'])
        pinch_dist_right = math.hypot(thumb['x'] - middle['x'], thumb['y'] - middle['y'])
        palm_size = math.hypot(wrist['x'] - middle_mcp['x'], wrist['y'] - middle_mcp['y'])
        
        if palm_size == 0: return 'none', pinch_dist_left
        
        ratio_left = pinch_dist_left / palm_size
        ratio_right = pinch_dist_right / palm_size
        
        left_thresh = self.pinch_rel if self.is_pinching_left else self.pinch_act
        if ratio_left < left_thresh:
            self.is_pinching_left = True
            return 'left', ratio_left
        else:
            self.is_pinching_left = False
            
        right_thresh = self.pinch_rel if self.is_pinching_right else self.two_finger_pinch
        if ratio_right < right_thresh:
            self.is_pinching_right = True
            return 'right', ratio_right
        else:
            self.is_pinching_right = False
            
        return 'none', ratio_left
        
    def classify_heuristically(self, landmarks):
        # Calculate palm size for normalization
        wrist = landmarks[0]
        middle_mcp = landmarks[9]
        palm_size = math.hypot(wrist['x'] - middle_mcp['x'], wrist['y'] - middle_mcp['y'])
        if palm_size == 0:
            return "None", 0.0

        # Check which fingers are extended
        index_extended = is_finger_extended(landmarks, 8, 6)
        middle_extended = is_finger_extended(landmarks, 12, 10)
        ring_extended = is_finger_extended(landmarks, 16, 14)
        pinky_extended = is_finger_extended(landmarks, 20, 18)
        
        # For thumb, check distance to index MCP relative to palm size
        thumb_tip = landmarks[4]
        index_mcp = landmarks[5]
        thumb_dist = math.hypot(thumb_tip['x'] - index_mcp['x'], thumb_tip['y'] - index_mcp['y'])
        thumb_extended = (thumb_dist / palm_size) > 0.95

        # Heuristic rules:
        if index_extended and not middle_extended and not ring_extended and not pinky_extended:
            return "Index Point", 1.0
            
        if index_extended and middle_extended and not ring_extended and not pinky_extended:
            return "V-Sign", 1.0
            
        if not index_extended and not middle_extended and not ring_extended and not pinky_extended:
            # Check for Thumbs Up (thumb extended, others curled)
            if thumb_extended:
                # Verify the thumb tip is higher than the wrist
                if thumb_tip['y'] < landmarks[2]['y']:
                    return "Thumbs Up", 1.0
            return "Closed Fist", 1.0
            
        if index_extended and middle_extended and ring_extended and pinky_extended:
            return "Open Palm", 1.0
            
        return "None", 0.0

    def _classify_gesture(self, landmarks):
        """Classify a single hand's gesture using heuristic + SVM fallback."""
        heuristic_gesture, heuristic_conf = self.classify_heuristically(landmarks)
        
        gesture = "None"
        confidence = 0.0
        
        if heuristic_gesture != "None":
            gesture = heuristic_gesture
            confidence = heuristic_conf
        elif self.model:
            try:
                features = FeatureExtractor.extract_features(landmarks)
                pred = self.model.predict([features])[0]
                probs = self.model.predict_proba([features])[0]
                confidence = np.max(probs)
                
                if confidence > 0.70:
                    gesture = pred
            except Exception:
                pass
        
        return gesture, confidence

    def process(self, hand_data):
        """Process a single hand dict (backward-compatible, used for dominant hand)."""
        if not hand_data:
            return None
            
        landmarks = hand_data['landmarks']
        t = time.time()
        
        # Absolute Mapping (Tutorial Logic)
        raw_x = landmarks[8]['x'] * self.camera_width
        raw_y = landmarks[8]['y'] * self.camera_height
        
        x3 = np.interp(raw_x, (self.frame_reduction, self.camera_width - self.frame_reduction), (0, self.screen_width))
        y3 = np.interp(raw_y, (self.frame_reduction, self.camera_height - self.frame_reduction), (0, self.screen_height))
        
        # Smoothening
        clocX = self.plocX + (x3 - self.plocX) / self.absolute_smoothing
        clocY = self.plocY + (y3 - self.plocY) / self.absolute_smoothing
        
        # Set target_x without flipping, since hand_tracker.py already flips the camera frame
        target_x = clocX
        target_y = clocY
        
        self.plocX, self.plocY = clocX, clocY
        
        # Zero out dx/dy compatibility
        smooth_dx, smooth_dy, alpha = 0.0, 0.0, 1.0
        
        pinch_type, pinch_dist = self.calculate_pinch_type(landmarks)
        
        # Classify gesture
        gesture, confidence = self._classify_gesture(landmarks)
                
        static_gesture = gesture
                
        # Dynamic Swipe Detection (with cooldown & directional consistency)
        wrist_x = landmarks[0]['x']
        wrist_y = landmarks[0]['y']
        self.wrist_history.append((wrist_x, wrist_y, t))
        
        if len(self.wrist_history) == self.wrist_history.maxlen and (t - self.last_swipe_time) > self.swipe_cooldown:
            dx = self.wrist_history[-1][0] - self.wrist_history[0][0]
            dy = self.wrist_history[-1][1] - self.wrist_history[0][1]
            
            # Check directional consistency: at least 60% of frame-to-frame
            # steps must agree with the overall swipe direction
            steps = list(self.wrist_history)
            dx_signs = [1 if steps[i+1][0] - steps[i][0] > 0 else -1 for i in range(len(steps)-1)]
            dy_signs = [1 if steps[i+1][1] - steps[i][1] > 0 else -1 for i in range(len(steps)-1)]
            
            swipe_detected = False
            
            if abs(dx) > 0.20:
                expected_sign = 1 if dx > 0 else -1
                consistency = sum(1 for s in dx_signs if s == expected_sign) / len(dx_signs)
                if consistency >= 0.60:
                    gesture = "Swipe Right" if dx > 0 else "Swipe Left"
                    confidence = 1.0
                    swipe_detected = True
            elif abs(dy) > 0.15:
                expected_sign = 1 if dy > 0 else -1
                consistency = sum(1 for s in dy_signs if s == expected_sign) / len(dy_signs)
                if consistency >= 0.60:
                    gesture = "Swipe Down" if dy > 0 else "Swipe Up"
                    confidence = 1.0
                    swipe_detected = True
            
            if swipe_detected:
                self.last_swipe_time = t
                self.wrist_history.clear()
                
        return {
            "has_hand": True,
            "gesture": gesture,
            "static_gesture": static_gesture,
            "confidence": confidence,
            "target_x": target_x,
            "target_y": target_y,
            "cursor_dx": smooth_dx,
            "cursor_dy": smooth_dy,
            "pinch_type": pinch_type,
            "timestamp": t,
            "hand_velocity": 0.0,
            "smoothing_alpha": self.absolute_smoothing,
            "pinch_dist": pinch_dist,
            "deadzone_active": False
        }

    def process_two_hands(self, hand_data):
        """
        Process multi-hand data from the tracker.
        Tags each hand as dominant or non-dominant based on config.
        Returns a unified state dict with both gestures and inter-hand distance.
        """
        if not hand_data or "hands" not in hand_data:
            return None
        
        hands_list = hand_data["hands"]
        if not hands_list:
            return None
        
        # --- Tag dominant vs non-dominant ---
        dominant_hand_data = None
        non_dominant_hand_data = None
        
        if len(hands_list) == 1:
            # Single hand — treat as dominant regardless of label
            dominant_hand_data = hands_list[0]
        else:
            # Two hands — match by handedness label
            # MediaPipe mirrors labels: when camera is flipped, "Right" label = user's right hand
            for h in hands_list:
                if h["handedness"] == self.dominant_hand:
                    if dominant_hand_data is None or h["handedness_score"] > dominant_hand_data["handedness_score"]:
                        dominant_hand_data = h
                else:
                    if non_dominant_hand_data is None or h["handedness_score"] > non_dominant_hand_data["handedness_score"]:
                        non_dominant_hand_data = h
            
            # Edge case: both hands labeled the same (rare)
            if dominant_hand_data is None:
                # Both labeled as non-dominant side — pick highest confidence as dominant
                sorted_hands = sorted(hands_list, key=lambda h: h["handedness_score"], reverse=True)
                dominant_hand_data = sorted_hands[0]
                non_dominant_hand_data = sorted_hands[1]
            elif non_dominant_hand_data is None:
                # Both labeled as dominant side — pick highest confidence as dominant
                sorted_hands = sorted(hands_list, key=lambda h: h["handedness_score"], reverse=True)
                dominant_hand_data = sorted_hands[0]
                non_dominant_hand_data = sorted_hands[1]
        
        # --- Process dominant hand (full pipeline: cursor, pinch, swipe) ---
        result = self.process(dominant_hand_data)
        if result is None:
            return None
        
        # Add dominant gesture key (same as 'gesture' for backward compat)
        result["dominant_gesture"] = result["gesture"]
        
        # --- Classify non-dominant hand ---
        if non_dominant_hand_data is not None:
            nd_gesture, nd_confidence = self._classify_gesture(non_dominant_hand_data["landmarks"])
            result["non_dominant_gesture"] = nd_gesture
            result["non_dominant_confidence"] = nd_confidence
        else:
            result["non_dominant_gesture"] = "None"
            result["non_dominant_confidence"] = 0.0
        
        # --- Compute inter-hand distance ---
        if non_dominant_hand_data is not None and dominant_hand_data is not None:
            dom_index = dominant_hand_data["landmarks"][8]
            nd_index = non_dominant_hand_data["landmarks"][8]
            raw_dist = math.hypot(
                dom_index['x'] - nd_index['x'],
                dom_index['y'] - nd_index['y']
            )
            # Normalize to 0.0-1.0 by dividing by frame diagonal (sqrt(1^2 + 1^2) ≈ 1.414)
            FRAME_DIAGONAL = math.sqrt(2.0)
            inter_hand_distance = min(1.0, raw_dist / FRAME_DIAGONAL)
            result["inter_hand_distance"] = inter_hand_distance
        else:
            result["inter_hand_distance"] = None
        
        return result

def run_ml_pipeline(landmark_queue, state_queue, config=None):
    if config is None: config = {}
    pipeline = MLPipeline(config)
    print("[ML Process] Started (2-hand mode).")
    
    while True:
        data = landmark_queue.get()
        if data is None:
            state = {
                "has_hand": False,
                "gesture": "None",
                "static_gesture": "None",
                "dominant_gesture": "None",
                "non_dominant_gesture": "None",
                "non_dominant_confidence": 0.0,
                "inter_hand_distance": None,
                "confidence": 0.0,
                "pinch_type": "none",
                "timestamp": time.time()
            }
        else:
            state = pipeline.process_two_hands(data)
            # process_two_hands may return None if classification fails
            if state is None:
                state = {
                    "has_hand": False,
                    "gesture": "None",
                    "static_gesture": "None",
                    "dominant_gesture": "None",
                    "non_dominant_gesture": "None",
                    "non_dominant_confidence": 0.0,
                    "inter_hand_distance": None,
                    "confidence": 0.0,
                    "pinch_type": "none",
                    "timestamp": time.time()
                }
            
        if state_queue.full():
            try:
                state_queue.get_nowait()
            except Exception:
                pass
        state_queue.put(state)

