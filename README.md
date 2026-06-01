# Redesigned Gesture-Controlled PC Interface

This project implements a touchless PC interface using hand gestures via a webcam. It is a highly optimized, modular, and UX-first control system built with Python, MediaPipe, OpenCV, and PyAutoGUI.

## Redesigned Features

### 1. Dual-State System Machine (Anti-Fatigue)
- **Active Mode**: The system responds to your hand gestures. Shows a green HUD layout.
- **Suspended/Standby Mode**: Gestures are ignored, allowing you to type or rest your hands. Shows an orange HUD layout.
- **Toggle Gesture**: Hold a **Shaka Sign** (Thumb and Pinky extended) for 1.5 seconds to toggle between Active and Suspended modes.

### 2. Smooth, Adaptive Mouse Cursor
- Uses **Adaptive Exponential Moving Average (EMA)** filtering to smooth the cursor.
- When moving slowly, the smoothing is high to eliminate finger tremor for high-precision clicks.
- When moving quickly, the smoothing drops to minimize latency and drag.
- Coordinates are mapped using a centralized **Interaction Zone** box so you don't need to stretch your arms to the edge of the frame.

### 3. Analog / Continuous Controls
- **Scrolling**: Transition into the **V-Sign** gesture to anchor scrolling. Move your hand up/down relative to the anchor point to scroll continuously. The scrolling speed scales with hand displacement.
- **Volume**: Open your hand in the **Open Palm** gesture. Raise or lower your hand inside the interaction zone to dynamically adjust system volume (0-100%). A sleek slider indicator is rendered on the HUD.

### 4. Safety Fail-safes
- **Thumbs Up** triggers window states:
  - Hold for **1 second**: Minimizes the current window.
  - Hold for **3 seconds**: Triggers **Alt+F4** (Close Window). A red circular countdown ring tracks progress around your thumb, allowing you to easily pull away if triggered by mistake.
- Action cooldown gates prevent gesture spamming.

### 5. AI/ML Scalability (Dataset Exporter)
- Press **'d'** on your keyboard to instantly write the current hand frame's 21 3D landmarks (normalized relative to the wrist and scaled to palm size) to `gestures_dataset.csv`.
- This dataset format is ready-to-train for classical ML models (SVM, Random Forests, MLPs) to classify gestures dynamically instead of using rule-based thresholds.

---

## Gesture-Action Mapping Reference

| Gesture | Action | UX & Ergonomic Reasoning |
| :--- | :--- | :--- |
| **Shaka Sign** (Thumb + Pinky) | **Toggle Active/Standby** | Holds for 1.5s. Distinct gesture that doesn't conflict with normal typing or mouse navigation. |
| **Index Point** | **Mouse Navigation** | Most natural and precise pointing shape. |
| **Pinch Index** (Thumb + Index) | **Left Click / Drag & Drop** | Mimics natural grabbing/pinching movements. Hold to drag files/windows. |
| **Pinch Middle** (Thumb + Middle) | **Right Click** | Clean separation from Left Click. Fires once per pinch. |
| **V-Sign** (Index + Middle) | **Analog Scroll Up/Down** | Moving hand up/down scrolls continuously. Speed matches hand distance from activation anchor. |
| **Open Palm** | **Analog Volume Control** | Raising/lowering hand maps directly to absolute master volume level. |
| **OK Sign** | **Media Play / Pause** | Requires an 8-frame hold. Hard to trigger accidentally. |
| **Thumbs Up** | **Window Min / Alt+F4** | Hold 1s to Minimize. Hold 3s to Close. HUD progress ring shows safety countdown. |

---

## Setup & Installation

1. Create a virtual environment:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate     # Windows
   source .venv/bin/activate  # macOS / Linux
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the interface orchestrator:
```bash
python gesture_control.py
```

### Keybinds
- **ESC**: Exit the camera window.
- **d / D**: Export current landmark coordinates to `gestures_dataset.csv`.
