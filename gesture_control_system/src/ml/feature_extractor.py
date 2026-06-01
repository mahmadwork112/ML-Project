import numpy as np
import math

class FeatureExtractor:
    @staticmethod
    def extract_features(landmarks):
        """
        Extracts translation and scale-invariant features from MediaPipe landmarks.
        Input: list of 21 dicts with 'x', 'y', 'z'
        Output: 1D numpy array of 63 normalized coordinates
        """
        # 1. Translate wrist (landmark 0) to origin
        wrist = landmarks[0]
        translated = []
        for lm in landmarks:
            translated.append([
                lm['x'] - wrist['x'],
                lm['y'] - wrist['y'],
                lm['z'] - wrist['z']
            ])
            
        # 2. Scale normalization (divide by max distance from origin)
        max_dist = 0
        for pt in translated:
            dist = math.sqrt(pt[0]**2 + pt[1]**2 + pt[2]**2)
            if dist > max_dist:
                max_dist = dist
                
        if max_dist == 0:
            max_dist = 1.0 # Prevent division by zero
            
        normalized = []
        for pt in translated:
            normalized.append([
                pt[0] / max_dist,
                pt[1] / max_dist,
                pt[2] / max_dist
            ])
            
        # 3. Flatten to 1D array (63 features)
        return np.array(normalized).flatten()
