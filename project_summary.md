# Intelligent Spatial Interaction Framework (ISIF)
### *Comprehensive System Deep Dive & Architecture Reference*

---

> [!NOTE]
> This document provides an exhaustive, production-grade architectural and algorithmic breakdown of the **Intelligent Spatial Interaction Framework (ISIF)**. It covers everything from the initial prototype codebase to the high-performance, FSM-driven, multi-threaded, two-handed, zero-latency spatial computing engine.

---

## 🗺️ Architectural Evolution: Prototype vs. Production

ISIF was evolved from a single-threaded gesture recognition script into a modular, concurrent, multiprocessed framework. The table below highlights this transition:

| Architectural Metric | Legacy Prototype (`gesture_control.py`) | Production Framework (`gesture_control_system/`) |
| :--- | :--- | :--- |
| **Concurrency Model** | Single-threaded, synchronous | 4-Process Multiprocessing (`multiprocessing` queues) |
| **Latency & Performance** | Frame bottlenecking (~15–20 FPS, visible cursor lag) | Parallelized pipelines (30+ FPS, zero perceived lag) |
| **Cursor Position Mapping** | Direct coordinate mapping with high jitter | Frame reduction box + exponential smoothing + adaptive filtering |
| **Cursor Stabilization** | Raw coordinate inputs (noisy webcam frames) | Dual filters: `OneEuroFilter` & `VelocityAdaptiveSmoother` |
| **Cursor Control API** | standard `pyautogui.moveTo` (micro-stutters) | Hardware-level Win32 API (`ctypes.windll.user32.SetCursorPos`) |
| **Pinch Click & Drag** | Immediate state firing (subject to flickering) | Hysteresis thresholds (`0.18`/`0.25`) + FSM temporal click gates |
| **Multi-Hand Support** | Single hand only (no modifier support) | 2-hand processing (dominant vs. non-dominant tracking) |
| **Modifiers & Chords** | None | 5 dynamic modifiers + 2 two-handed override states |
| **Scroll Engine** | Instantaneous relative scroll ticks | State anchor-based analog scroll (velocity & displacement mapped) |
| **App-Specific Profiles** | Hardcoded global mappings | Caching context manager with separate profile maps |
| **User Interface (HUD)** | Raw OpenCV frame overlays (obstructs work) | Transparent, click-through, glassmorphic PyQt6 HUD |

---

## 🏗️ Concurrent Multiprocessing Framework

To guarantee real-time performance and eliminate the computational bottleneck of running computer vision, machine learning, OS automation, and user interface rendering in a single loop, ISIF isolates these workloads into **four independent CPU processes** communicating via high-performance, non-blocking `multiprocessing.Queue` buffers:

```mermaid
graph TB
    subgraph "Process 1: Core Hand Tracker (hand_tracker.py)"
        CAM[Webcam Capture] --> CV_FLIP[Mirror Flip & CLAHE]
        CV_FLIP --> MP_HANDS[MediaPipe Hands]
        MP_HANDS --> LM_QUEUE[landmark_queue (maxsize=2)]
    end

    subgraph "Process 2: Machine Learning Pipeline (classifier.py)"
        LM_QUEUE --> FE["Feature Extractor<br/>(Wrist Translation & Scale Normalization)"]
        FE --> H_ENG[Heuristic Classifier]
        FE --> SVM_ENG[SVM RBF Fallback]
        H_ENG --> DUAL_HAND[Dominant / Non-Dominant Tagging]
        SVM_ENG --> DUAL_HAND
        DUAL_HAND --> STATE_QUEUE[state_queue (maxsize=2)]
    end

    subgraph "Process 3: Interaction & Action Dispatcher (main.py)"
        STATE_QUEUE --> GSM[Gesture State Machine]
        GSM --> ACT_DISP[Action Dispatcher]
        ACT_DISP --> WIN32[ctypes.windll.user32 SetCursorPos]
        ACT_DISP --> PYAUTOGUI[pyautogui OS Keyboard/Mouse Events]
        GSM --> HUD_QUEUE[hud_queue (maxsize=2)]
    end

    subgraph "Process 4: Premium HUD Overlay (overlay.py)"
        HUD_QUEUE --> PYQT[PyQt6 Click-Through HUD Engine]
    end
```

---

## 🧠 Deep-Dive: Module Breakdown & Algorithms

### 1. Process 1: Core Hand Tracker (`hand_tracker.py`)
This process manages webcam video capture, frames preprocessing, and hand landmark extraction.

*   **Dual Hand Capturing**: Runs MediaPipe Hands configured with `max_num_hands=2`, `min_detection_confidence=0.7`, and `min_tracking_confidence=0.5`. Set to `model_complexity=0` to ensure lightning-fast CPU inference.
*   **Video Processing**: Flips the BGR frames horizontally (`cv2.flip(frame, 1)`) so gestures mirror user movements.
*   **Landmark Packaging**: Iterates through detected hands and maps the 21 joints to normalized `(x, y, z)` coordinates.
*   **Data Structure**: Packs results into a JSON-serializable list containing landmark coordinates, individual bounding boxes `(x_min, y_min, x_max, y_max)`, handedness labels (`'Left'` or `'Right'`), and classification confidence scores.
*   **Safety Queue**: Pushes packaged frames to `landmark_queue`. If the queue fills up, it performs a non-blocking `get_nowait()` to discard stale frames, ensuring the ML process receives the most up-to-date data.

---

### 2. Process 2: Machine Learning & Classification Pipeline (`classifier.py`)
This process receives raw hand data and transforms it into spatial coordinates and gesture predictions.

#### A. Spatial Normalization (`feature_extractor.py`)
To make gesture classification invariant to hand size, position in frame, or distance from the camera, landmarks are normalized using translation and scale-invariant transforms:
1.  **Translation Invariance**: The wrist joint ($L_0$) is chosen as the local origin. The coordinates of all other landmarks ($L_i$) are translated relative to $L_0$:
    $$\vec{p'}_i = \vec{p}_i - \vec{p}_0$$
2.  **Scale Invariance**: The system calculates the maximum Euclidean distance from the origin ($L_0$) to any other joint, and normalizes all vectors by this value:
    $$D_{max} = \max_i \left( \|\vec{p'}_i\| \right)$$
    $$\vec{p''}_i = \frac{\vec{p'}_i}{D_{max}}$$
3.  **Dimensionality Reduction**: The normalized $x, y, z$ coordinates of the 21 landmarks are flattened into a 63-dimensional feature array ($21 \times 3$).

#### B. Dual-Tier Classification Engine
*   **Tier 1: Heuristic Engine (Mathematical Rules)**: Compares the Euclidean distances of fingertip joints relative to their MCP (Metacarpophalangeal) joints to identify extended fingers ($D_{tip} > D_{pip}$):
    *   `Index Point`: Only index finger extended.
    *   `V-Sign`: Index and middle fingers extended.
    *   `Thumbs Up`: Only thumb extended and positioned above the index MCP joint.
    *   `Closed Fist`: All fingers curled inward toward the palm.
    *   `Open Palm`: All fingers fully extended.
*   **Tier 2: SVM Classifier Fallback (`gesture_svm.pkl`)**: If heuristic rules return `None`, the 63-dimensional normalized features are fed into a Support Vector Machine (SVM) trained with a Radial Basis Function (RBF) kernel and probability mapping enabled. The gesture is classified if the SVM probability exceeds $0.70$.

#### C. Temporal Dynamic Swipe Recognition
Discrete swipes are tracked dynamically to prevent accidental triggers from static hand positions:
*   A sliding history queue (`wrist_history`, max size 15) captures the wrist's $(x, y, t)$ coordinates.
*   **Velocity & Displacement Gates**: Checks if the overall displacement over 15 frames exceeds horizontal ($|dx| > 0.20$) or vertical ($|dy| > 0.15$) thresholds.
*   **Directional Consistency Filter**: Ensures that at least **60% of the frame-to-frame movements** share the same directional sign as the overall swipe. This filters out random movements and hand jitter.
*   **Cooldown Lock**: Imposes a 1-second cooldown after a swipe triggers, clearing the wrist history buffer.

#### D. Scale-Invariant Pinch Hysteresis Math
To prevent clicking jitter when a user's hand hovers right at the activation boundary, the system uses a dual-threshold hysteresis loop:
*   **Reference Normalization**: Pinch distances are divided by `palm_size` (distance between the wrist $L_0$ and middle MCP joint $L_9$), making the metric scale-invariant:
    $$R_{pinch} = \frac{\text{Distance}(L_4, L_8)}{\text{Distance}(L_0, L_9)}$$
*   **Dual-Threshold Deadband**:
    *   **Pinch Activation**: Triggered when $R_{pinch}$ drops below `0.18`.
    *   **Pinch Release**: Only triggered once $R_{pinch}$ rises back above `0.25`.
*   This design eliminates rapid clicking states on the boundary:

```
Pinch Ratio (R_pinch) Decreasing:  ==================| (0.18: PINCH ACTIVE) ---------> CLICK
Pinch Ratio (R_pinch) Increasing:  <----------------- (0.25: PINCH RELEASE) ==========| IDLE
```

---

### 3. Cursor Stabilization & Smoothing (`cursor_stabilizer.py`)
Camera tracking is naturally noisy. To deliver precise cursor movements, ISIF uses two smoothing algorithms:

#### A. One Euro Filter
The **1 Euro Filter** is a first-order low-pass filter with an adaptive cutoff frequency. It filters out high-frequency jitter at low speeds (high smoothing) and reduces lag during fast movements (low smoothing):
1.  **Smoothing Factor ($\alpha$)**: Calculated using the sampling period ($T_e$) and cutoff frequency ($f_c$):
    $$\alpha = \frac{2 \pi f_c T_e}{2 \pi f_c T_e + 1}$$
2.  **Adaptive Cutoff Frequency ($f_c$)**: Dynamically scales based on the absolute derivative of the signal (velocity):
    $$f_c = f_{min} + \beta \cdot |d\hat{x}|$$
    *   $f_{min}$ (default 1.0): Minimum cutoff frequency for high smoothing at low speeds.
    *   $\beta$ (default 0.0): Sensitivity to velocity changes.

#### B. Velocity-Adaptive Smoother
This smoother adjusts the interpolation parameter ($\alpha$) based on the current hand velocity:
*   **Low Speeds ($V \le V_{min}$)**: Applies heavy smoothing ($\alpha_{low} = 0.10$).
*   **High Speeds ($V \ge V_{max}$)**: Applies light smoothing ($\alpha_{high} = 0.85$), minimizing lag.
*   **Linear Interpolation**: Smoothly scales between these boundaries for velocities in between:
    $$\alpha = \alpha_{low} + \frac{V - V_{min}}{V_{max} - V_{min}} \cdot (\alpha_{high} - \alpha_{low})$$
*   **Output Coordinate Mapping**:
    $$x_{smooth} = \alpha \cdot x_{raw} + (1 - \alpha) \cdot x_{previous}$$

---

### 4. Process 3: State Machine & Interaction Logic (`state_machine.py` & `dispatcher.py`)

#### A. Finite State Machine (FSM) State Map
An FSM manages state transitions and blocks conflicting inputs to ensure system stability.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> TRACKING: Dominant Hand Detected
    TRACKING --> IDLE: Hand Lost > 300ms
    
    TRACKING --> CURSOR_MODE: Gesture = "Index Point"
    CURSOR_MODE --> TRACKING: Gesture != "Index Point" & Release > 400ms
    
    CURSOR_MODE --> PINCH_CLICK: Left Pinch < 0.18
    PINCH_CLICK --> CURSOR_MODE: Released Pinch < 200ms (Fires Left Click)
    PINCH_CLICK --> DRAGGING: Held Pinch >= 200ms
    DRAGGING --> CURSOR_MODE: Released Pinch (Fires Mouse Up)
    
    TRACKING --> SCROLL_MODE: Gesture = "V-Sign"
    SCROLL_MODE --> TRACKING: Gesture != "V-Sign"
    
    TRACKING --> LOCKED: Gesture = "Closed Fist"
    LOCKED --> TRACKING: Gesture != "Closed Fist"
    
    TRACKING --> ZOOM_MODE: Both Hands = "Index Point"
    ZOOM_MODE --> TRACKING: Conditions Broken
    
    TRACKING --> SYSTEM_PAUSE: Both Hands = "Closed Fist"
    SYSTEM_PAUSE --> IDLE: Conditions Broken
```

*   **FSM Timing & Debounce Controls**:
    *   *Debounce Cooldown*: Forces a `150ms` delay between state changes to prevent accidental transitions.
    *   *Action Persistence voting*: Static gestures must remain consistent for at least `3 frames` before a state transition is accepted.
    *   *Hand-Loss Timeout*: If the hand is lost, the system remains in its current state for `300ms` before returning to `IDLE` to handle temporary camera blockages.

#### B. Non-Dominant Hand Modifiers
When two hands are present, the system maps the non-dominant hand to modifiers, providing dual-handed control:

```
+-----------------------------------------------------------------------------------+
|               NON-DOMINANT MODIFIERS (Real-Time Gesture Chords)                   |
+----------------------+--------------------+---------------------------------------+
| Non-Dominant Gesture | Modifier State     | Behavioral Impact                     |
+----------------------+--------------------+---------------------------------------+
| Open Palm            | PRECISION_MODE     | Divides dominant cursor speed by 4.0  |
| Thumbs Up            | RIGHT_CLICK_MOD    | Converts left-pinch tap to Right Click|
| V-Sign               | AXIS_LOCK          | Clamps drag motion to strict H or V   |
| Index Point          | HORIZONTAL_SCROLL  | Converts scroll mode to hscroll       |
| Open Palm            | UNDO_REDO_MOD      | Dominant fist hold triggers Ctrl+Z/Y  |
+----------------------+--------------------+---------------------------------------+
```

1.  **Precision Mode (`PRECISION_MODE`)**: Dampens cursor movement by a factor of 4 (`precision_mode_divisor: 4.0`), allowing pixel-perfect desktop control:
    $$x_{effective} = x_{previous} + \frac{x_{raw} - x_{previous}}{4.0}$$
2.  **Axis Lock Mode (`AXIS_LOCK`)**: Clamps mouse movements during dragging to the axis with the larger initial delta. It waits for an initial 5-pixel movement to determine the locking direction:
    *   *Horizontal Lock*: Restricts movement to the $X$ axis, clamping $Y$ to the starting drag coordinate.
    *   *Vertical Lock*: Restricts movement to the $Y$ axis, clamping $X$ to the starting drag coordinate.
3.  **Horizontal Scroll Mode (`HORIZONTAL_SCROLL`)**: Converts vertical wrist movements in Scroll Mode into horizontal scroll inputs via `pyautogui.hscroll()`.
4.  **Undo/Redo Gesture Chord (`UNDO_REDO_MOD`)**: Uses the dominant hand's Closed Fist status when the non-dominant hand is showing an Open Palm:
    *   *Fist Release < 3 frames*: Fires `Ctrl+Z` (Undo).
    *   *Fist Hold $\ge$ 3 frames*: Fires `Ctrl+Y` (Redo).

#### C. Two-Hand Override States
These states trigger instantly when both hands perform identical gestures:
1.  **System Pause Mode (`SYSTEM_PAUSE`)**: Triggered when both hands make a `Closed Fist`. It pauses all cursor movements and automation actions, showing a red "SYSTEM PAUSED" status on the HUD.
2.  **Zoom Mode (`ZOOM_MODE`)**: Triggered when both hands show the `Index Point` gesture. The system calculates the normalized distance between both index fingertips. The delta of this distance scales directly to Windows scroll wheel clicks:
    $$\Delta_{distance} = \text{Distance}_{current} - \text{Distance}_{previous}$$
    $$\text{Wheel Notches} = \Delta_{distance} \times 120 \times \text{zoom\_sensitivity} \times 10$$
    This value is dispatched directly using ctypes, enabling fast and intuitive zoom controls.

---

### 5. Zero-Latency OS Dispatcher (`dispatcher.py` & `context.py`)

#### A. Direct Win32 ctypes Cursor Interfacing
To eliminate the micro-stutters and input lag caused by cross-platform automation libraries, ISIF uses direct Windows system calls on Windows OS:
```python
import ctypes
# Sets screen cursor coordinates directly in the OS mouse input queue (0ms overhead)
ctypes.windll.user32.SetCursorPos(target_x, target_y)
```
Non-Windows platforms fallback gracefully to PyAutoGUI with `pyautogui.PAUSE = 0` and `FAILSAFE = False` to prevent input bottlenecks and crashes.

#### B. Double-Click Drift Snapping Protection
Pinching to click naturally causes the hand to drift slightly. Without snapping, the OS may register this as two separate single clicks at different spots, failing to trigger a double click.
*   **Snapping Guard**: If a left-click occurs within `500ms` and `40 pixels` of the previous click, the dispatcher snaps the cursor back to the exact coordinates of the first click.
*   This ensures double clicks register perfectly every time, even with physical hand drift.

```
Click 1 at (960, 540) ---> Click Registered
Click 2 at (963, 538) (within 0.5s & 40px) ---> Snaps cursor back to (960, 540) ---> Perfect Double Click!
```

#### C. Anchor-Based Scrolling
Scroll Mode uses an anchor-based displacement algorithm rather than relative velocity:
1.  On entering Scroll Mode, the system saves the current $Y$ coordinate as `scroll_anchor`.
2.  Each frame, it calculates the displacement relative to this anchor:
    $$\text{Displacement} = \frac{\text{scroll\_anchor} - Y_{current}}{\text{Screen Height}}$$
3.  If the displacement exceeds the deadzone (`0.05`), it scales the scroll speed by `15.0`:
    $$\text{Scroll Value} = \text{Displacement} \times \text{scroll\_speed\_multiplier}$$
4.  This design lets users scroll quickly by moving their hand further from the anchor, and pause scrolling by returning their hand to the anchor.

#### D. Context-Aware Profile Manager (`context.py`)
To prevent desktop commands from conflicting with applications, a Context Manager monitors the active OS window.
*   **Window Title Caching**: Queries the active window title using `pygetwindow.getActiveWindow()`. It caches the active window profile for `500ms` to avoid calling expensive OS APIs on every frame.
*   **Application Mappings**: Maps the active application to specialized profiles based on title keywords:
    *   *Browser* (chrome, edge, firefox, brave): Remaps swipes to Browser Back/Forward.
    *   *Media* (spotify, vlc, youtube): Remaps swipes and pinches to Media Play/Pause and volume control.
    *   *Presentation* (powerpoint, google slides): Remaps swipes to Next/Previous slide.
    *   *IDE* (vscode, pycharm): Activates developer shortcuts.
    *   *File Manager* (explorer, finder): Enhances navigation control.
    *   *Global*: Standard fallback profile.

---

### 6. PyQt6 HUD Glassmorphic Overlay (`overlay.py`)
This process runs a high-performance PyQt6 desktop overlay, providing real-time feedback without blocking mouse clicks or keyboard inputs.

*   **Window Properties**: Custom PyQt6 window flags create a borderless, transparent, stays-on-top, and click-through overlay:
    ```python
    Qt.WindowType.FramelessWindowHint | 
    Qt.WindowType.WindowStaysOnTopHint | 
    Qt.WindowType.Tool | 
    Qt.WindowType.WindowTransparentForInput
    ```
*   **Glassmorphic Design**: Uses styled CSS-like QSS declarations to render a semi-transparent container panel:
    `background-color: rgba(20, 20, 25, 220); border: 2px solid rgba(0, 255, 255, 0.4); border-radius: 12px;`
*   **Information Rows**: Displays the active application context, FSM state, recognized gestures, active modifiers, and triggered actions.
*   **Real-time Debug Panel**: Shows metrics for pinch distance, smoothing alpha, hand velocity, deadzone status, persistence frame counts, and inter-hand distance.
*   **Status Indicators**: Color-coded badges instantly show the system status:
    *   *Tracking Active*: Green dot.
    *   *Cursor Locked*: Purple dot.
    *   *System Paused*: Red dot.
    *   *Zoom Active*: Gold dot.

---

## 🛠️ Data Collection & Model Training Workflows

For custom spatial environments, ISIF provides scripts to collect hand gesture data and train the SVM classifier.

```
                                      DATA WORKFLOW
                                     
 +-------------------------+      +-------------------------+      +-------------------------+
 |                         |      |                         |      |                         |
 |  Run collect_data.py    | ---> | Capture 300 frames per  | ---> | Extract 63-dimensional  |
 |                         |      | gesture class           |      | invariant features      |
 +-------------------------+      +-------------------------+      +-------------------------+
                                                                                |
                                                                                v
 +-------------------------+      +-------------------------+      +-------------------------+
 |                         |      |                         |      |                         |
 | Save model to           | <--- | Train SVM Classifier    | <--- | Append data to          |
 | models/gesture_svm.pkl  |      | with RBF Kernel         |      | data/gesture_dataset.csv|
 +-------------------------+      +-------------------------+      +-------------------------+
```

### 1. Data Collection Script (`collect_data.py`)
1.  Allows selecting from six target gesture classes: `Open Palm`, `Closed Fist`, `Index Point`, `V-Sign`, `Pinch`, `Thumbs Up`.
2.  Opens the camera feed, draws a MediaPipe skeleton over the hand, and waits for the user to press `r` to record.
3.  Captures 300 frames of coordinates, normalizes the landmarks through `FeatureExtractor`, and appends the features to `data/gesture_dataset.csv`.
4.  *Tip*: Users should move and tilt their hand slightly during recording to capture variation in angle, depth, and lighting.

### 2. Model Training Script (`train_model.py`)
1.  Loads data from `data/gesture_dataset.csv`.
2.  Splits the dataset into training (80%) and testing (20%) sets using stratified splitting to ensure balanced classes.
3.  Initializes an SVM Classifier using a Radial Basis Function (RBF) kernel:
    ```python
    from sklearn.svm import SVC
    clf = SVC(kernel='rbf', probability=True, C=10.0, gamma='scale')
    ```
    *   `kernel='rbf'`: Handles non-linear spatial boundaries.
    *   `probability=True`: Enables outputting confidence scores for FSM hysteresis logic.
    *   `C=10.0`: Prevents underfitting while maintaining high generalization.
4.  Outputs classification metrics, a confusion matrix, and saves the trained classifier to `models/gesture_svm.pkl`.

---

## 📁 File Structure Reference

```
c:\Users\legen\OneDrive\Desktop\ML Project - Copy\
│
├── requirements.txt                    # Top-level dependencies file
├── gesture_control.py                  # Original single-threaded prototype (kept for reference)
│
└── gesture_control_system/             # Production codebase
    │
    ├── main.py                         # Core framework entrypoint and process orchestrator
    ├── requirements.txt                # System-specific python dependencies
    │
    ├── config/
    │   └── gesture_config.yaml         # Centralized YAML configurations
    │
    ├── data/
    │   └── gesture_dataset.csv         # Collected training samples (CSV format)
    │
    ├── models/
    │   └── gesture_svm.pkl             # Serialized trained SVM classifier
    │
    ├── scripts/
    │   ├── collect_data.py             # Data collection utility
    │   └── train_model.py              # SVM model training script
    │
    └── src/
        ├── __init__.py
        │
        ├── core/
        │   ├── __init__.py
        │   └── hand_tracker.py         # Process 1: MediaPipe capture & landmark extractor
        │
        ├── ml/
        │   ├── __init__.py
        │   ├── feature_extractor.py    # Spatial normalization module
        │   ├── classifier.py           # Process 2: Gesture classification pipeline
        │   └── cursor_stabilizer.py    # One Euro & Velocity-Adaptive smoothing filters
        │
        ├── interaction/
        │   ├── __init__.py
        │   ├── context.py              # Window-caching application context monitor
        │   ├── state_machine.py        # FSM and two-hand gesture chord manager
        │   └── dispatcher.py           # Process 3: OS command & SetCursorPos controller
        │
        └── ui/
            ├── __init__.py
            └── overlay.py              # Process 4: Premium transparent PyQt6 HUD Overlay
```

---

## 📋 Developer & User Integration Checklist

To run the production framework:
1.  Navigate to the `gesture_control_system` directory.
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  Ensure your webcam is connected.
4.  Launch the system:
    ```bash
    python main.py
    ```
5.  Check the transparent HUD in the top-right corner of your screen.
6.  *Verify the interaction features*:
    *   [ ] **Single-Hand Cursor**: Point with your index finger to move the cursor.
    *   [ ] **Left Click**: Pinch your index and thumb. Release quickly to click, or hold to drag.
    *   [ ] **Right Click**: Pinch your middle finger and thumb.
    *   [ ] **Scroll**: Raise your index and middle fingers (V-sign) and move your hand vertically.
    *   [ ] **Cursor Lock**: Make a closed fist to freeze the cursor.
    *   [ ] **Precision Mode**: Raise your non-dominant hand (Open Palm) while moving the cursor with your dominant hand to slow it down.
    *   [ ] **Axis Lock**: Make a V-sign with your non-dominant hand while dragging to restrict movement to the horizontal or vertical axis.
    *   [ ] **Zoom**: Raise both index fingers (Zoom Mode) and move them closer or further apart to zoom.
    *   [ ] **System Pause**: Make a closed fist with both hands to pause all tracking.
