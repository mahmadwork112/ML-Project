import cv2
import mediapipe as mp
import time

def run_tracker(landmark_queue, debug_video=False):
    """
    Process that handles webcam capture and MediaPipe inference.
    Pushes extracted landmarks and bounding box info to the landmark_queue.
    Supports up to 2 hands — sends a dict with key "hands" containing a list.
    """
    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(
        model_complexity=0, # Use 0 for faster performance in real-time
        min_detection_confidence=0.7,
        min_tracking_confidence=0.5,
        max_num_hands=2
    )
    
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    
    print("[Tracker] Started Camera and MediaPipe (2-hand mode).")
    
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
            
        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        results = hands.process(rgb_frame)
        
        hand_data = None
        if results.multi_hand_landmarks:
            hands_list = []
            for hand_landmarks, handedness in zip(results.multi_hand_landmarks, results.multi_handedness):
                # Extract landmarks as list of dicts (x, y, z)
                landmarks = [{"x": lm.x, "y": lm.y, "z": lm.z} for lm in hand_landmarks.landmark]
                
                # Bounding box
                x_min = min([lm['x'] for lm in landmarks])
                y_min = min([lm['y'] for lm in landmarks])
                x_max = max([lm['x'] for lm in landmarks])
                y_max = max([lm['y'] for lm in landmarks])
                
                classification = handedness.classification[0]
                hands_list.append({
                    "landmarks": landmarks,
                    "bbox": (x_min, y_min, x_max, y_max),
                    "handedness": classification.label,       # 'Left' or 'Right'
                    "handedness_score": classification.score   # Confidence 0.0-1.0
                })
            
            hand_data = {"hands": hands_list}
                
        # Non-blocking put
        if landmark_queue.full():
            try:
                landmark_queue.get_nowait() # Remove old
            except Exception:
                pass
        landmark_queue.put(hand_data)
        
        if debug_video:
            if results.multi_hand_landmarks:
                for hand_lms in results.multi_hand_landmarks:
                    mp.solutions.drawing_utils.draw_landmarks(frame, hand_lms, mp_hands.HAND_CONNECTIONS)
            cv2.imshow("Debug Video Feed", frame)
            if cv2.waitKey(1) & 0xFF == 27:
                break
                
    cap.release()
    cv2.destroyAllWindows()
    print("[Tracker] Stopped.")
