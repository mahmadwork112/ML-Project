# ISIF Phase 2 — Complete Interaction System Redesign

Evolve the project from a gesture recognition demo into an **AI-powered touchless spatial interaction framework** with professional state-machine control, temporal/geometric feature engineering, and a focus on extreme stability before adding complex vocabulary.

---

## User Review Required

> [!IMPORTANT]
> **Prioritized Execution Order**: As requested, we will execute in this strict sequence:
> 1. Gesture State Machine (Stability & Logic)
> 2. Enhanced Feature Extraction (Geometric + Temporal)
> 3. Temporal Gesture Recognition
> 4. HUD Improvements
> 5. Two-Hand Interaction
> 6. Virtual Keyboard (Minimal Viable)
>
> Please confirm if you are ready for me to begin Phase 1 execution immediately, or if there are any final tweaks to the revised mappings below.

---

## Proposed Gesture Vocabulary (HCI-Optimized)

### Ergonomic Design Principles Applied
- **Low-effort gestures** (Pinch, Index Point) for **frequent actions** (click, cursor)
- **Medium-effort gestures** (V-Sign) for **occasional actions** (scroll)
- **High-effort/distinct gestures** (Open Palm) for **mode toggles** (safety gates)
- **Dynamic gestures** (Swipes) for **discrete triggers** (navigation)
- **Temporal gates** (hold duration) for **system actions** (desktop, tracking toggle)

### Static Pose Gestures

| Gesture | Action | Mode | Ergonomic Rationale |
|:---|:---|:---|:---|
| **Index Point** | Cursor tracking | All | Most natural pointing pose; lowest fatigue |
| **Pinch (Thumb+Index)** | Left Click / Drag | All | Mimics real-world grab; tap = click, hold = drag |
| **Two-Finger Pinch (Thumb+Middle)** | Right Click | All | Distinct from left click; fires once per pinch |
| **Closed Fist** | Cursor Lock (freeze) | Global | Pauses tracking without losing position |
| **V-Sign** | Scroll Mode (analog) | All | Hand up/down = scroll; speed ∝ displacement |
| **Open Palm** (hold 1.5s) | Toggle Tracking ON/OFF | All | Safety toggle; distinct shape prevents accidents, reduces fatigue |
| **Thumbs Up** (hold 1s) | Show Desktop | Global | Reliable, easily debounced system action |
| **Thumbs Up** | Volume Up | Media | Replaces complex swipes for simple media control |
| **Open Palm** | Volume Down | Media | Distinct counter-action to Thumbs Up |
| **Pinch Tap / OK Sign** | Play/Pause | Media | Low cognitive load, re-uses standard click interaction |

### Dynamic Motion Gestures

| Gesture | Action | Mode | Detection Method |
|:---|:---|:---|:---|
| **Swipe Up** | Volume Up | Global | Wrist velocity + direction |
| **Swipe Down** | Volume Down | Global | Wrist velocity + direction |
| **Swipe Left** | Browser Back / Prev Tab | Browser | Wrist velocity + direction |
| **Swipe Right** | Browser Forward / Next Tab | Browser | Wrist velocity + direction |
| **Circular Motion** (Deferred) | Seek / Volume Wheel | Media | Deferred to Phase 6 / Future |
| **Wave** (Deferred) | Show Desktop | Global | Replaced by Thumbs Up Hold |

---

## Architecture Overview

```mermaid
graph TB
    subgraph "Process 1: Tracker"
        CAM[Webcam] --> MP[MediaPipe Hands]
        MP --> LQ[landmark_queue]
    end

    subgraph "Process 2: ML Pipeline"
        LQ --> FE["Enhanced Feature Extractor<br/>(geometric + temporal)"]
        FE --> SVM[Static Gesture Classifier<br/>SVM / Random Forest]
        FE --> TMP["Temporal Classifier<br/>(Sequence Window)"]
        SVM --> CONF[Confidence Stabilizer]
        TMP --> CONF
        CONF --> SQ[state_queue]
    end

    subgraph "Process 3: Interaction Engine"
        SQ --> GSM["Gesture State Machine"]
        GSM --> DISP[Action Dispatcher]
        DISP --> OS[OS Commands]
        GSM --> HQ[hud_queue]
    end

    subgraph "Process 4: HUD"
        HQ --> HUD["Enhanced HUD Overlay"]
    end
```

---

## Gesture State Machine

```mermaid
stateDiagram-v2
    [*] --> IDLE

    IDLE --> TRACKING: Hand detected
    TRACKING --> IDLE: Hand lost (300ms timeout)

    TRACKING --> CURSOR_MODE: Index Point detected
    CURSOR_MODE --> TRACKING: Gesture changed

    CURSOR_MODE --> PINCH_CLICK: Pinch onset (< 50ms)
    PINCH_CLICK --> CURSOR_MODE: Pinch release (< 200ms = click)
    PINCH_CLICK --> DRAGGING: Pinch held > 200ms

    DRAGGING --> CURSOR_MODE: Pinch release → mouseUp

    TRACKING --> SCROLL_MODE: V-Sign detected
    SCROLL_MODE --> TRACKING: Gesture changed
    
    TRACKING --> LOCKED: Closed Fist detected (Global)
    LOCKED --> TRACKING: Fist released

    TRACKING --> STANDBY: Open Palm held 1.5s
    STANDBY --> TRACKING: Open Palm held 1.5s

    TRACKING --> TRANSITION: Ambiguous gesture
    TRANSITION --> TRACKING: Resolved (debounce 150ms)
```

### State Transition Rules

| From State | Trigger | To State | Guard Condition |
|:---|:---|:---|:---|
| IDLE | Hand appears | TRACKING | Confidence > 60% for 3 frames |
| TRACKING | Hand lost | IDLE | No hand for 300ms |
| TRACKING | Index Point | CURSOR_MODE | Confidence > 75% for 5 frames |
| CURSOR_MODE | Pinch onset | PINCH_CLICK | Pinch ratio < 0.25 for 2 frames |
| PINCH_CLICK | Pinch held > 200ms | DRAGGING | — |
| PINCH_CLICK | Pinch release < 200ms | CURSOR_MODE | Fires left click |
| CURSOR_MODE | V-Sign | SCROLL_MODE | Confidence > 80% for 5 frames |
| TRACKING | Closed Fist | LOCKED | Confidence > 85% for 5 frames (Global mode only) |
| Any | Open Palm 1.5s | STANDBY | Temporal gate to toggle tracking |
| STANDBY | Open Palm 1.5s | TRACKING | Temporal gate to toggle tracking |
| Any | Ambiguous | TRANSITION | Confidence < 60% |
| TRANSITION | Resolved | Previous state | Confidence > 75% for 3 frames |

---

## Proposed Changes

### Phase 1 — Gesture State Machine & Core Architecture Redesign

The foundational phase. Replaces the frame-independent dispatcher with a proper state machine, adds configuration management, and restructures the interaction loop.

---

#### [NEW] [gesture_config.yaml](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/config/gesture_config.yaml)

Central configuration file for all tunable parameters:
- Pinch thresholds, confidence thresholds, cooldown durations
- State transition timing (debounce, temporal gates, hold durations)
- Gesture → action mappings per mode
- Feature extraction parameters
- HUD display settings

#### [NEW] [state_machine.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/interaction/state_machine.py)

Core `GestureStateMachine` class implementing:
- State enum: `IDLE, TRACKING, CURSOR_MODE, PINCH_CLICK, DRAGGING, SCROLL_MODE, LOCKED, STANDBY, TRANSITION`
- `transition(gesture_state)` method with guard conditions
- Debounce logic: 150ms minimum between state changes
- Temporal gates: configurable hold-duration requirements for mode toggles
- Gesture persistence validation: N-of-M frame voting before accepting a gesture change
- Safety mechanisms: destructive actions require explicit hold durations
- State history ring buffer for rollback on false triggers

#### [MODIFY] [dispatcher.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/interaction/dispatcher.py)

- Remove frame-independent gesture processing (`cooldown` counter, `last_gesture` tracking)
- Replace with state-machine-driven dispatch: the dispatcher receives **state transitions** from the state machine, not raw gestures
- Add `PinchClassifier` for tap vs. hold vs. drag detection (duration-based)
- Add scroll mode handler: anchor point + displacement-based analog scrolling
- Add cursor lock handler (Global only)
- Update media mappings to new low-cognitive-load defaults
- Add right-click via two-finger pinch (thumb+middle distance)

#### [MODIFY] [context.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/interaction/context.py)

- Add caching (check active window every 500ms instead of every frame)
- Add IDE mode detection keywords (`vscode`, `pycharm`, `intellij`)
- Add file manager keywords (`explorer`, `finder`)

#### [MODIFY] [main.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/main.py)

- Load `gesture_config.yaml` and pass config dict to all processes via queue initialization
- Wire the state machine into the dispatcher loop
- Add graceful shutdown signaling via sentinel values

---

### Phase 2 — Enhanced Feature Extraction & Confidence Stabilization

Dramatically improves recognition accuracy by adding geometric and temporal features.

---

#### [MODIFY] [feature_extractor.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/feature_extractor.py)

Expand from 63 features to ~145 features:

**Geometric features (new):**
- 5 finger bend angles (PIP joint angles for each finger)
- 10 inter-finger angular relationships (angles between adjacent finger MCPs)
- Wrist pitch/yaw from landmark[0] → landmark[9] vector
- Palm normal vector estimation
- Thumb opposition angle (thumb tip relative to palm plane)

**Temporal features (new — computed in classifier, passed in):**
- Wrist velocity (dx/dt, dy/dt)
- Wrist acceleration (d²x/dt², d²y/dt²)
- Fingertip velocity vectors for index and thumb
- Landmark motion magnitude (sum of all landmark deltas frame-to-frame)

**Normalization improvements:**
- Hand-size normalization using palm_size (wrist → middle MCP distance) instead of max_dist
- Distance-aware scaling: features weighted by estimated hand-to-camera distance (using bbox area as proxy)

#### [NEW] [confidence_filter.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/confidence_filter.py)

- `RollingConfidenceFilter`: exponential moving average of confidence scores over N frames
- `TemporalStabilityScorer`: measures how stable the predicted class has been over a sliding window
- `GesturePersistenceValidator`: requires gesture to be predicted for K-of-N consecutive frames before accepting
- `AdaptivePinchThreshold`: dynamically adjusts pinch distance threshold based on measured palm size

#### [MODIFY] [classifier.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/classifier.py)

- Integrate temporal feature computation (velocity, acceleration from landmark history)
- Integrate `RollingConfidenceFilter` and `GesturePersistenceValidator`
- Add adaptive pinch threshold using palm-size normalization
- Add two-finger pinch detection (thumb+middle) for right-click
- Output enriched state dict including: `fsm_gesture` (stabilized), `raw_gesture`, `confidence_stable`, `pinch_type` (`none`, `left`, `right`), `hand_velocity`, `scroll_displacement`

#### [MODIFY] [cursor_stabilizer.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/cursor_stabilizer.py)

- Add velocity-adaptive `min_cutoff`: when hand moves fast, reduce filtering for lower latency; when slow, increase filtering for precision
- Add `reset()` method for state machine to call when transitioning out of CURSOR_MODE

---

### Phase 3 — Temporal ML Pipeline (Random Forest + Sequence Models)

Adds sequence-aware classification for dynamic gestures and improves static gesture accuracy.

---

#### [MODIFY] [train_model.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/scripts/train_model.py)

- Train a **Random Forest** classifier alongside SVM on the expanded feature set
- Add cross-validation and hyperparameter grid search
- Output comparative accuracy report
- Save both models; the better one is used as primary

#### [NEW] [sequence_classifier.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/sequence_classifier.py)

- `SequenceWindowClassifier`: collects N-frame windows of features, classifies the window as a dynamic gesture using a Random Forest trained on windowed features
- Dynamic gesture labels: `Swipe Up`, `Swipe Down`, `Swipe Left`, `Swipe Right`

#### [NEW] [collect_dynamic_data.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/scripts/collect_dynamic_data.py)

- Data collection tool for dynamic gestures: records 15-frame windows of landmarks while the user performs swipes
- Saves to `dynamic_gesture_dataset.csv`

#### [NEW] [train_sequence_model.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/scripts/train_sequence_model.py)

- Trains the sequence window classifier on `dynamic_gesture_dataset.csv`
- Saves as `dynamic_gesture_rf.pkl`

#### [MODIFY] [classifier.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/classifier.py)

- Integrate `SequenceWindowClassifier` as a parallel classification head
- Hybrid pipeline: SVM classifies static pose per-frame, sequence classifier classifies motion patterns over windows
- Final gesture = merge of both outputs with priority rules (dynamic overrides static if confidence > threshold)

---

### Phase 4 — HUD Overlay Redesign

Updates the HUD to reflect the new state machine, show the active FSM state, and provide richer visual feedback.

---

#### [MODIFY] [overlay.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ui/overlay.py)

- Add **FSM State** display row showing the current state machine state with color-coded badge
- Add **Confidence Bar**: horizontal mini-bar showing rolling confidence level (0–100%)
- Update `get_action_for_gesture` to use the new gesture vocabulary mappings
- Add visual indicator when in STANDBY mode (dim the entire HUD + show "TRACKING OFF" overlay)
- Add visual indicator when in LOCKED mode (show lock icon + "CURSOR LOCKED" text)
- Add scroll mode indicator showing scroll direction and speed
- Add transition animation: brief flash/pulse when state changes

---

### Phase 5 — Two-Hand Interaction System

Enables a second hand to act as a modifier or independent controller.

---

#### [MODIFY] [hand_tracker.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/core/hand_tracker.py)

- Change `max_num_hands` from 1 to 2
- Output both hands' landmarks with handedness labels
- Designate primary hand (dominant) vs. modifier hand based on handedness

#### [NEW] [two_hand_processor.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/two_hand_processor.py)

- Detect two-hand gestures:
  - **Pinch Zoom**: both hands pinching + moving apart/together → Ctrl+scroll (zoom)
  - **Rotate**: both hands pinching + rotating → rotation value output
  - **Gesture Chords**: left hand pose acts as modifier for right hand action (e.g., left fist + right swipe = different action than right swipe alone)
  - **Spatial Mode Switch**: left hand open palm in different quadrants = different modes

#### [MODIFY] [classifier.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/classifier.py)

- Process both hands independently through the feature pipeline
- Merge into a combined state dict with `primary_hand` and `modifier_hand` entries

---

### Phase 6 — Virtual Keyboard (Minimal Viable)

Adds a stable, low-latency floating virtual keyboard overlay with pinch-tap selection.

---

#### [NEW] [virtual_keyboard.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ui/virtual_keyboard.py)

Minimal viable keyboard focused on stability:
- Floating QWERTY grid overlay rendered via PyQt6
- Grid cells highlight on hover (index fingertip mapped to grid coordinates)
- Pinch-tap on a cell types the character via `pyautogui.press()`
- Stabilized key dwell logic to prevent jitter
- Special keys: Backspace, Space, Enter, Shift
- NO predictive text (to ensure performance and low latency)

---

## Fatigue Reduction Strategies

| Strategy | Implementation |
|:---|:---|
| **Passive tracking** | Index Point (natural rest pose) for cursor — no effort |
| **Temporal gates** | Destructive/mode-change gestures require holds — no accidental triggers |
| **Standby mode** | Open Palm hold (1.5s) → system ignores all input → user rests arm safely |
| **Cursor lock** | Closed Fist → cursor freezes → user can lower hand without losing position |
| **Adaptive zones** | Cursor mapping uses center-biased interaction zone — no arm stretching |
| **Minimal gesture set** | Frequent actions use lowest-effort poses; rare actions use distinct poses |

---

## Ambiguity Resolution Strategies

| Strategy | Implementation |
|:---|:---|
| **N-of-M voting** | Gesture must be predicted for K frames out of last N before accepted |
| **Confidence hysteresis** | Entry threshold (75%) higher than exit threshold (60%) — prevents oscillation |
| **State-aware filtering** | In CURSOR_MODE, only transitions to PINCH or SCROLL are allowed — other gestures ignored |
| **Transition buffer** | 150ms debounce between any state changes |
| **Geometric disambiguation** | V-Sign vs. Index Point resolved by measuring middle finger extension angle |
| **Velocity gating** | Swipes require minimum velocity — slow drifts don't trigger |

---

## Verification Plan

### Automated Tests
- Syntax validation: `python -m py_compile` on all modified/new files
- Unit tests for state machine transitions (test all edges in the state diagram)
- Unit tests for confidence filter (verify EMA, persistence validation)
- Unit tests for feature extractor (verify output dimensionality, normalization)

### Integration Tests
- Run `python gesture_control_system/main.py` after each phase
- Verify no process crashes, HUD renders, gestures are recognized
- Test each gesture → action mapping in each context mode

### Manual Verification
- Perform each gesture and verify correct state transitions on HUD
- Test ambiguity scenarios (transitioning between similar gestures)
- Test fatigue: use system for 5+ minutes and verify no false triggers
- Test standby toggle and cursor lock
