import cv2
import mediapipe as mp
import pandas as pd
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.ml.feature_extractor import FeatureExtractor

def main():
    gestures = ["Open Palm", "Closed Fist", "Index Point", "V-Sign", "Pinch", "Thumbs Up"]
    print("Gesture Data Collection Tool")
    print("Available gestures:")
    for i, g in enumerate(gestures):
        print(f"[{i}] {g}")
        
    choice = input("Enter the number of the gesture to record: ")
    try:
        gesture_label = gestures[int(choice)]
    except (IndexError, ValueError):
        print("Invalid choice.")
        return

    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
    os.makedirs(data_dir, exist_ok=True)
    csv_file = os.path.join(data_dir, "gesture_dataset.csv")

    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)
    
    cap = cv2.VideoCapture(0)
    print(f"\nRecording data for '{gesture_label}'.")
    print("Press 'r' to start recording for 300 frames. Move your hand slightly to capture variance.")
    print("Press 'q' to quit.")
    
    recording = False
    frame_count = 0
    max_frames = 300
    dataset = []
    
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret: break
        
        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb_frame)
        
        if results.multi_hand_landmarks:
            hand_landmarks = results.multi_hand_landmarks[0]
            mp.solutions.drawing_utils.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            
            if recording:
                landmarks = [{"x": lm.x, "y": lm.y, "z": lm.z} for lm in hand_landmarks.landmark]
                features = FeatureExtractor.extract_features(landmarks)
                
                row = [gesture_label] + features.tolist()
                dataset.append(row)
                frame_count += 1
                
                if frame_count >= max_frames:
                    print("\nRecording complete!")
                    recording = False
                    break
                    
        # UI overlays
        cv2.putText(frame, f"Gesture: {gesture_label}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,0,0), 2)
        if recording:
            cv2.putText(frame, f"Recording: {frame_count}/{max_frames}", (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,255), 2)
        else:
            cv2.putText(frame, "Press 'r' to start", (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,255,0), 2)
            
        cv2.imshow("Data Collection", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('r') and not recording:
            recording = True
            frame_count = 0
            
    cap.release()
    cv2.destroyAllWindows()
    
    # Save dataset
    if dataset:
        columns = ["label"] + [f"f{i}" for i in range(len(dataset[0])-1)]
        df = pd.DataFrame(dataset, columns=columns)
        if os.path.exists(csv_file):
            df.to_csv(csv_file, mode='a', header=False, index=False)
        else:
            df.to_csv(csv_file, index=False)
        print(f"Saved {len(dataset)} samples to {csv_file}")

if __name__ == '__main__':
    main()
