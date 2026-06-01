# Advanced AI-Powered Gesture Control System Architecture

This document outlines the complete architectural redesign of the gesture-controlled PC interface, transitioning it from a rule-based script into a research-grade, machine-learning-powered Human-Computer Interaction (HCI) framework.

## 1. System Architecture & Module Breakdown

To achieve real-time performance while running complex ML models, we must move away from the current single-threaded loop and adopt a multi-process architecture.

```mermaid
graph TD
    A[Webcam Process] -->|Shared Memory/Queue: Raw Frames| B(MediaPipe Inference Process)
    B -->|Queue: Landmarks & Bounding Box| C(ML Classification & Tracking Process)
    C -->|Queue: Detected Gestures/Cursor Pos| D(Action Dispatcher & Context Manager)
    D -->|OS Commands| E[Operating System]
    B -.->|Processed Frames & HUD Data| F[HUD / UI Process]
    C -.->|Confidence/States| F
```

### Module Breakdown
* **`core/camera.py`**: Dedicated thread/process for high-FPS frame grabbing.
* **`core/hand_tracker.py`**: MediaPipe wrapper.
* **`ml/classifier.py`**: SVM/Random Forest/MLP models for static gestures.
* **`ml/dynamic_recognizer.py`**: LSTM or 1D-CNN for dynamic gesture trajectories.
* **`ml/cursor_stabilizer.py`**: Kalman filter or 1 Euro Filter implementation.
* **`interaction/context.py`**: Active window detection.
* **`interaction/dispatcher.py`**: Maps gestures to OS actions based on context.
* **`ui/overlay.py`**: Transparent PyQt6 or CustomTkinter overlay for a professional HUD.

## 2. Recommended Folder Structure

```text
gesture_control_system/
├── data/                    # Dataset storage (raw videos, extracted features)
├── models/                  # Trained ML models (.pkl, .h5, .onnx)
├── src/
│   ├── core/                # Core tracking and camera capture
│   ├── ml/                  # Machine learning models and feature extraction
│   ├── interaction/         # Action dispatch and context awareness
│   ├── ui/                  # HUD and configuration UI
│   └── utils/               # Math helpers, config loaders, loggers
├── scripts/
│   ├── collect_data.py      # Script to build custom dataset
│   ├── train_model.py       # Training pipeline
│   └── evaluate.py          # Confusion matrix and benchmarking
├── config/                  # YAML config files (gestures, sensitivity)
├── main.py                  # System entry point
├── requirements.txt
└── README.md
```

## 3. ML Pipeline & Feature Engineering

**Feature Engineering:**
Raw (x, y, z) coordinates are scale and translation dependent. We must normalize them.
1. Make the wrist (Landmark 0) the origin (0,0,0).
2. Calculate pairwise distances between key landmarks (e.g., fingertips to thumb).
3. Calculate joint angles (e.g., angle between intermediate phalanges and proximal phalanges).
4. Flatten these distances and angles into a feature vector (e.g., 1D array of 40-60 features).

**Classification Pipeline:**
* **Static Gestures:** Scikit-Learn's SVM (Support Vector Machine) or Random Forest. MLP (PyTorch) if the dataset grows large. SVM is excellent for high-dimensional geometric features and provides confidence scoring (`predict_proba`).
* **Dynamic Gestures:** Store the last N frames of the wrist coordinate or center of mass. Feed this trajectory into a lightweight LSTM or simply compute velocity vectors.

## 4. Cursor Control System

To implement a smooth "air mouse":
1. **Tracking Point:** Use the Index Fingertip (Landmark 8) or the midpoint between Thumb and Index (for pinching).
2. **Stabilization:** Implement the **1 Euro Filter** or a **Kalman Filter**. This is critical to eliminate micro-jitters without adding noticeable latency.
3. **Screen Mapping:** Map a central "active zone" in the webcam frame to the full screen resolution using `numpy.interp` to reduce arm fatigue.
4. **Clicking:** Detect "Pinch" distance. When distance < threshold, trigger `mousedown`. When released, trigger `mouseup`. This enables drag-and-drop.

## 5. Context-Aware Interaction

Use libraries like `pygetwindow` or `psutil` (Windows) to detect the active application in the foreground. Load specific profiles dynamically via a YAML config:

* **Global Mode:** Cursor control, volume up/down, workspace switching.
* **Browser Mode (Chrome/Edge):** Swipe left/right for Back/Forward, Pinch to zoom.
* **Media Mode (Spotify/VLC):** Open palm for Play/Pause, rotating finger for volume dial.
* **Presentation Mode (PowerPoint):** Subtle finger flicks for Next/Previous slide.

## 6. Professional UI/HUD

Instead of drawing directly on OpenCV frames (which looks unpolished), use **PyQt6** to create a borderless, transparent, click-through overlay window on the user's screen.
* **Visuals:** Modern glowing aesthetics (glassmorphism).
* **Metrics:** Render real-time FPS, ML Confidence Score bars, and an Active Profile badge.
* **Feedback:** Show a ripple animation on the cursor when a "click" is registered.

## 7. Robustness & Optimization

* **Adaptive Thresholding:** Adjust CLAHE dynamically based on overall frame brightness.
* **Re-acquisition Logic:** If MediaPipe loses the hand, pause cursor updates and gently fade out the HUD rather than snapping the cursor to a random position.
* **Multiprocessing:** The heaviest operations are MediaPipe inference and ML inference. Running them in a separate process ensures the camera read loop never drops frames.

## 8. Dataset Collection & Evaluation

**Data Collection Pipeline (`collect_data.py`):**
1. Display a prompt (e.g., "Perform 'V-Sign'").
2. Record 5 seconds of landmark data while the user moves their hand slightly to capture variance.
3. Save as CSV: `[label, f1, f2, ... fn]`.

**Evaluation Metrics:**
* Generate a **Confusion Matrix** using `sklearn.metrics` to prove that "V-Sign" and "Index Point" no longer overlap.
* Target **>98% accuracy** on static gestures using SVM.
* Measure **inference latency**: Aim for <10ms for the ML pipeline.

## 9. Final Project Positioning

Position this project as an **"Intelligent Spatial Interaction Framework (ISIF)"**.
* **Elevator Pitch:** "A hardware-agnostic, AI-powered spatial interface that transforms standard webcams into high-fidelity, context-aware human-computer interaction devices."
* **Value Propositions:**
  * **Accessibility:** Empowers users with motor disabilities to navigate complex OS environments without a physical mouse.
  * **Hygiene/Medical:** Touchless interface for sterile environments (operating rooms).
  * **Productivity:** Next-generation spatial computing for 3D modeling and presentation control.

## User Review Required
> [!IMPORTANT]
> The transition to a multiprocess architecture and a PyQt-based HUD is a significant paradigm shift. Please confirm if you want to implement the transparent GUI overlay vs continuing with OpenCV window overlays.

> [!WARNING]
> Building an ML classifier requires creating a dataset. Are you prepared to run a data collection script and record samples for each gesture, or would you prefer I provide a pre-trained model on standard gestures if possible?

## Open Questions
> [!NOTE]
> 1. Which ML framework do you prefer for the gesture classifier? Scikit-Learn (easier, faster to implement) or PyTorch/TensorFlow (better for complex neural networks)?
> 2. Are you developing this exclusively on Windows right now, or should we strictly maintain cross-platform support for the new features?

## Verification Plan
1.  **Architecture Setup**: Create the multi-process scaffold and verify camera feed + MediaPipe runs at >30 FPS smoothly.
2.  **Dataset Tooling**: Write and test the `collect_data.py` script. Verify it saves valid feature vectors to a CSV.
3.  **Model Training**: Train an SVM and verify accuracy and confusion matrix.
4.  **Cursor Control**: Implement the 1 Euro filter and test air-mouse stability and drag-and-drop.
5.  **Context Engine**: Verify the system detects app switching and changes behavior profiles dynamically.
