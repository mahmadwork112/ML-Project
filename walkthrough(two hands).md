# Two-Hand Gesture Control — Walkthrough

All changes passed Python syntax verification (`py_compile` on all 6 files).

---

## Files Changed

### [gesture_config.yaml](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/config/gesture_config.yaml)
Added new `two_hand:` section at the bottom:
```yaml
two_hand:
  dominant_hand: "Right"        # change to "Left" if needed
  zoom_sensitivity: 1.5
  precision_mode_divisor: 4.0
```

---

### [hand_tracker.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/core/hand_tracker.py)
- `max_num_hands=1` → `max_num_hands=2`
- Now iterates **all** detected hands instead of breaking after the first
- Sends `{"hands": [...]}` dict with `handedness_score` on each hand entry
- Debug overlay now draws landmarks on both hands when `debug_video=True`

---

### [classifier.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/classifier.py)
- Extracted `_classify_gesture(landmarks)` — shared heuristic+SVM logic used for both hands
- Added `process_two_hands(hand_data)` — receives multi-hand list, tags dominant/non-dominant by `handedness` label from config, handles the rare edge case where both hands get the same label (picks by `handedness_score`)
- Cursor, pinch, and swipe logic run only on the **dominant** hand via the existing `process()` call — **no changes to hysteresis thresholds**
- `inter_hand_distance` = Euclidean distance between index fingertips (landmark 8), normalized 0–1 by frame diagonal (~1.414)
- `run_ml_pipeline` now calls `process_two_hands()` and guards against `None` returns

Return dict additions (backward compatible):
| New Key | Meaning |
|---|---|
| `dominant_gesture` | Same as `gesture` — dominant hand |
| `non_dominant_gesture` | Off-hand gesture string |
| `non_dominant_confidence` | Off-hand confidence 0–1 |
| `inter_hand_distance` | Normalized 0–1, or `None` if 1 hand |

---

### [state_machine.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/interaction/state_machine.py)
New enum:
```python
class ModifierState(Enum):
    NONE, PRECISION_MODE, RIGHT_CLICK_MOD,
    AXIS_LOCK, HORIZONTAL_SCROLL, UNDO_REDO_MOD
```
New FSM states: `ZOOM_MODE`, `SYSTEM_PAUSE`

`_compute_modifier_state()` runs **every frame**, no persistence, instant:

| Condition | Result |
|---|---|
| Both Closed Fist + 2 hands | → `SYSTEM_PAUSE` (overrides everything) |
| Both Index Point + 2 hands | → `ZOOM_MODE` |
| Non-dom Open Palm + Dom Closed Fist | `UNDO_REDO_MOD` |
| Non-dom Open Palm | `PRECISION_MODE` |
| Non-dom Thumbs Up | `RIGHT_CLICK_MOD` |
| Non-dom V-Sign | `AXIS_LOCK` |
| Non-dom Index Point | `HORIZONTAL_SCROLL` |
| Otherwise | `NONE` |

`modifier_state` is injected into `state_dict` as a string for downstream use.

---

### [dispatcher.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/interaction/dispatcher.py)
| State + Modifier | Behavior |
|---|---|
| `SYSTEM_PAUSE` | Early return — no dispatch at all |
| `CURSOR_MODE` + `PRECISION_MODE` | Cursor interpolates at `1/precision_divisor` speed |
| `PINCH_CLICK` → `left_click` + `RIGHT_CLICK_MOD` | Emits right-click instead |
| `DRAGGING` + `AXIS_LOCK` | Clamps movement to H or V axis (determined by first 5px of drag) |
| `SCROLL_MODE` + `HORIZONTAL_SCROLL` | `pyautogui.hscroll()` instead of `pyautogui.scroll()` |
| `ZOOM_MODE` | `inter_hand_distance` delta → `mouse_event(MOUSEEVENTF_WHEEL)` via ctypes |
| `UNDO_REDO_MOD` + brief Closed Fist (<3 frames) | `Ctrl+Z` |
| `UNDO_REDO_MOD` + held Closed Fist (≥3 frames) | `Ctrl+Y` |

Scroll is now **anchor-based**: stores `target_y` at scroll entry, computes displacement each frame — no more dependency on the old `cursor_dy` field.

---

### [overlay.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ui/overlay.py)
Two new HUD rows between Gesture and Action:
- **Off-Hand** — shows non-dominant gesture + confidence %
- **Modifier** — shows active modifier state, color-coded:

| Modifier | Color |
|---|---|
| NONE | dim gray |
| PRECISION_MODE | cyan `#00d2ff` |
| RIGHT_CLICK_MOD | orange `#ff9500` |
| AXIS_LOCK | purple `#af52de` |
| HORIZONTAL_SCROLL | green `#34c759` |
| UNDO_REDO_MOD | red `#ff3b30` |

New debug panel row: **Inter-Hand Dist** (gold when active, N/A otherwise)

New status indicators:
- `SYSTEM_PAUSE` → red dot + "SYSTEM PAUSED"
- `ZOOM_MODE` → gold dot + "ZOOM ACTIVE"

---

## Bugs Found & Fixed During Audit

| # | File | Bug | Fix |
|---|---|---|---|
| 1 | `dispatcher.py` | `cursor_dy` NameError in `SCROLL_MODE` — the old variable was never defined in the new architecture | Replaced with anchor-based scroll: store `target_y` on entry, compute frame displacement |
| 2 | `classifier.py` | `process_two_hands()` could return `None` but `run_ml_pipeline` put it directly on the queue, crashing the dispatcher | Added fallback `has_hand=False` state dict when return is `None` |
| 3 | `dispatcher.py` | `process_fsm_output` had no guard against `None` state_dict | Added early `return` if `state_dict is None` |

---

## Manual Test Checklist

- [ ] One hand only → all existing single-hand gestures work identically (Index Point cursor, V-Sign scroll, pinch click/drag, swipes)
- [ ] Left hand Open Palm + Right hand Index Point → cursor moves noticeably slower (÷4)
- [ ] Left hand Thumbs Up + Right hand pinch-tap → right-click context menu appears
- [ ] Left hand V-Sign + Right hand drag → movement locks to H or V axis
- [ ] Left hand Index Point + Right hand V-Sign → scroll goes horizontal
- [ ] Both hands Index Point, spread apart/together → zoom in/out
- [ ] Left hand Open Palm + Right hand brief Closed Fist → Ctrl+Z fires
- [ ] Left hand Open Palm + Right hand held Closed Fist → Ctrl+Y fires
- [ ] Both hands Closed Fist → HUD shows "SYSTEM PAUSED", cursor stops moving
- [ ] HUD Off-Hand row updates when left hand is visible
- [ ] HUD Modifier row color changes with each modifier
- [ ] Debug panel Inter-Hand Dist shows value when both hands present
