# ISIF Phase 2 — Complete Interaction System Redesign

Evolve the project from a gesture recognition demo into an **AI-powered touchless spatial interaction framework** with professional state-machine control, temporal ML, two-hand interaction, and a virtual keyboard.

---

## User Review Required

> [!IMPORTANT]
> **Phased delivery**: This plan is split into **6 phases** to be executed incrementally. Each phase is independently testable. I recommend we execute **Phases 1–3 first** (core architecture), then circle back for Phases 4–6 (advanced features). Approve or adjust this phasing.

> [!IMPORTANT]
> **New gesture vocabulary**: The plan proposes specific gesture → action mappings based on HCI ergonomics. These differ slightly from your suggestions in a few areas (noted below). Please review and confirm.

> [!WARNING]
> **Data collection needed**: The enhanced feature extractor (Phase 2) changes the feature vector dimensionality from 63 → ~145 features. The existing `gesture_dataset.csv` and `gesture_svm.pkl` will need to be **recollected and retrained**. The old SVM will be kept as a fallback until new data is collected.

> [!CAUTION]
> **Two-hand tracking** (Phase 5) requires changing MediaPipe's `max_num_hands` from 1 to 2, which may reduce frame rate on lower-end hardware. This is optional and can be deferred.

---

## Open Questions

1. **Wave Gesture detection**: You proposed "Wave → Show Desktop". Wave is a multi-directional oscillation that requires LSTM/sequence modeling to detect reliably. Should we implement it in Phase 3 (temporal ML), or substitute with a simpler gesture (e.g. "Thumbs Up hold for 1s → Show Desktop") for now?

2. **Circular Motion**: Circular motion for media seeking/volume wheel is similarly complex. Should this be a Phase 3 LSTM target, or deferred to Phase 6 (future)?

3. **Virtual Keyboard scope**: Full air-typing with predictive text is a substantial standalone module. Should Phase 6 deliver a **minimal viable keyboard** (single-character pinch-tap on a floating QWERTY grid), or do you want the full predictive typing system?

4. **Closed Fist → Cursor Lock**: Your suggestion uses Closed Fist to freeze the cursor. This is useful but conflicts with "Closed Fist → Play/Pause" in media mode. Should Cursor Lock be **global-only**, or should we use a different gesture for media play/pause (e.g. OK Sign as the README suggests)?

---

## Proposed Gesture Vocabulary (HCI-Optimized)

### Ergonomic Design Principles Applied
- **Low-effort gestures** (Pinch, Index Point) for **frequent actions** (click, cursor)
- **Medium-effort gestures** (V-Sign, Thumbs Up) for **occasional actions** (scroll, play/pause)
- **High-effort/distinct gestures** (Open Palm, Shaka) for **mode toggles** (safety gates)
- **Dynamic gestures** (Swipes) for **discrete triggers** (volume, navigation)
- **Temporal gates** (hold duration) for **destructive actions** (close window)

### Static Pose Gestures

| Gesture | Action | Mode | Ergonomic Rationale |
|:---|:---|:---|:---|
| **Index Point** | Cursor tracking | All | Most natural pointing pose; lowest fatigue |
| **Pinch (Thumb+Index)** | Left Click / Drag | All | Mimics real-world grab; tap = click, hold = drag |
| **Two-Finger Pinch (Thumb+Middle)** | Right Click | All | Distinct from left click; fires once per pinch |
| **Closed Fist** | Cursor Lock (freeze) | Global | Pauses tracking without losing position |
| **V-Sign** | Scroll Mode (analog) | All | Hand up/down = scroll; speed ∝ displacement |
| **Open Palm** (hold 1.5s) | Pause/Resume Tracking | All | Safety toggle; distinct shape prevents accidents |
| **Thumbs Up** | Play/Pause | Media | Natural "OK" signal; hold 1s in global = Show Desktop |
| **OK Sign** (hold 0.8s) | Play/Pause (alt) | Media | Hard to accidentally form; temporal gate |
| **Shaka Sign** (hold 1.5s) | Toggle Active/Standby | All | Most distinct gesture; impossible to form accidentally |

### Dynamic Motion Gestures

| Gesture | Action | Mode | Detection Method |
|:---|:---|:---|:---|
| **Swipe Up** | Volume Up | Global/Media | Wrist velocity + direction |
| **Swipe Down** | Volume Down | Global/Media | Wrist velocity + direction |
| **Swipe Left** | Browser Back / Prev Tab | Browser | Wrist velocity + direction |
| **Swipe Right** | Browser Forward / Next Tab | Browser | Wrist velocity + direction |
| **Swipe Left** (Palm) | Previous Slide | Presentation | Swipe + static pose combo |
| **Swipe Right** (Palm) | Next Slide | Presentation | Swipe + static pose combo |
| **Wave** (Phase 3) | Show Desktop | Global | LSTM oscillation detection |
| **Circular Motion** (Phase 3) | Seek / Volume Wheel | Media | LSTM trajectory classification |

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
        FE --> TMP["Temporal Classifier<br/>(Sequence Window / LSTM)"]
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
    
    TRACKING --> LOCKED: Closed Fist detected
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
| TRACKING | Closed Fist | LOCKED | Confidence > 85% for 5 frames |
| Any | Open Palm 1.5s | STANDBY | Temporal gate |
| STANDBY | Open Palm 1.5s | TRACKING | Temporal gate |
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
- Add cursor lock handler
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
- Dynamic gesture labels: `Swipe Up`, `Swipe Down`, `Swipe Left`, `Swipe Right`, `Wave`, `Circular CW`, `Circular CCW`, `None`
- Replaces the hard-coded wrist displacement thresholds in `classifier.py`

#### [NEW] [collect_dynamic_data.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/scripts/collect_dynamic_data.py)

- Data collection tool for dynamic gestures: records 15-frame windows of landmarks while the user performs swipes, waves, circles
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
- Add visual indicator when in STANDBY mode (dim the entire HUD + show "PAUSED" overlay)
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

### Phase 6 — Virtual Keyboard (Concept + Minimal Implementation)

Adds a floating virtual keyboard overlay with pinch-tap character selection.

---

#### [NEW] [virtual_keyboard.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ui/virtual_keyboard.py)

Minimal viable keyboard:
- Floating QWERTY grid overlay rendered via PyQt6
- Grid cells highlight on hover (index fingertip mapped to grid coordinates)
- Pinch-tap on a cell types the character via `pyautogui.press()`
- Special keys: Backspace, Space, Enter, Shift
- Toggle on/off via a dedicated gesture (e.g., V-Sign hold for 1.5s)

Design concepts for future expansion:
- Predictive text using frequency-sorted word lists
- Swipe-to-type (trace a path through letters)
- T9-style reduced grid for faster selection
- Haptic feedback concepts for latency masking

---

## Fatigue Reduction Strategies

| Strategy | Implementation |
|:---|:---|
| **Passive tracking** | Index Point (natural rest pose) for cursor — no effort |
| **Temporal gates** | Destructive/mode-change gestures require holds — no accidental triggers from brief poses |
| **Standby mode** | Open Palm hold → system ignores all input → user rests |
| **Cursor lock** | Closed Fist → cursor freezes → user can lower hand without losing position |
| **Adaptive zones** | Cursor mapping uses center-biased interaction zone — no arm stretching |
| **Auto-standby** | After 30s of no gesture, auto-enter IDLE — system stops reacting |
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
| **Cooldown per action** | Discrete actions (volume, tab switch) have per-action cooldowns |

---

## Execution Order

| Phase | Description | New Files | Modified Files | Est. Complexity |
|:---|:---|:---|:---|:---|
| **1** | State Machine + Config | `state_machine.py`, `gesture_config.yaml` | `dispatcher.py`, `context.py`, `main.py` | High |
| **2** | Feature Extraction + Confidence | `confidence_filter.py` | `feature_extractor.py`, `classifier.py`, `cursor_stabilizer.py` | High |
| **3** | Temporal ML Pipeline | `sequence_classifier.py`, `collect_dynamic_data.py`, `train_sequence_model.py` | `classifier.py`, `train_model.py` | High |
| **4** | HUD Overlay Redesign | — | `overlay.py` | Medium |
| **5** | Two-Hand Interaction | `two_hand_processor.py` | `hand_tracker.py`, `classifier.py` | High |
| **6** | Virtual Keyboard | `virtual_keyboard.py` | — | High |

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
