# Gesture Control System - Phase 2 Implementation Plan

This plan details the implementation of Phase 2 improvements to enhance interaction stability, motion quality, and real-time usability, while preserving the existing system architecture.

## User Review Required
> [!IMPORTANT]
> Please review the proposed changes, particularly the relative cursor motion scaling and the new parameters added to `gesture_config.yaml`. Let me know if the default values for the hysteresis thresholds and acceleration look correct to you.

## Proposed Changes

---

### Configuration
Update the configuration to include the new parameters for Phase 2.

#### [MODIFY] [gesture_config.yaml](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/config/gesture_config.yaml)
- Add `pinch_activation_threshold` (e.g., 0.18) and `pinch_release_threshold` (e.g., 0.25) under `thresholds`.
- Add `persistence_frames` under `thresholds` (currently exists but will be strictly enforced).
- Add a new `motion` section with:
  - `relative_speed_multiplier`: Base speed for relative movement.
  - `acceleration_exponent`: Exponent for velocity-scaled movement.
  - `deadzone_threshold`: Minimum hand movement to register as cursor movement.
  - `smoothing_low_v`: Smoothing factor (alpha) at low velocities (e.g., 0.1 for heavy smoothing).
  - `smoothing_high_v`: Smoothing factor at high velocities (e.g., 0.8 for light smoothing).
  - `velocity_range`: The min and max velocities to interpolate smoothing between.

---

### Machine Learning / Processing Layer
Implement deadzones, adaptive smoothing, relative delta calculations, and hysteresis.

#### [MODIFY] [cursor_stabilizer.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/cursor_stabilizer.py)
- Create a new `VelocityAdaptiveSmoother` class that interpolates an exponential smoothing factor ($\alpha$) based on the current velocity, ensuring heavy smoothing at low speeds and light smoothing at high speeds.

#### [MODIFY] [classifier.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ml/classifier.py)
- **Hysteresis Pinch**: Store current pinch state. If currently pinching, use `pinch_release_threshold`. If not pinching, use `pinch_activation_threshold`.
- **Relative Motion**: Instead of absolute coordinates, calculate the difference (`dx`, `dy`) of the index finger tip from the previous frame.
- **Deadzones**: Check if the raw hand velocity `sqrt(dx^2 + dy^2)` is below the `deadzone_threshold`. If so, zero out the motion.
- **Velocity Scaling**: Apply the acceleration curve to the valid `dx`, `dy`.
- **Smoothing**: Use the new `VelocityAdaptiveSmoother` to smooth the *deltas* or the final coordinates.
- **Debug Info**: Add all necessary metrics (pinch distance, smoothing amount, hand velocity, deadzone state) to the output state dictionary.

---

### Interaction Layer
Enforce persistence and execute relative motion.

#### [MODIFY] [state_machine.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/interaction/state_machine.py)
- **Action Persistence**: Implement a sliding window/buffer for `raw_gesture`. A gesture will only update the `self.current_gesture` if it has been detected consistently for `persistence_frames` consecutive frames.
- Include the persistence count in the output state dictionary for the HUD.

#### [MODIFY] [dispatcher.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/interaction/dispatcher.py)
- **Relative Cursor Movement**: Update `move_cursor` to accept `dx` and `dy` (deltas) instead of absolute normalized coordinates.
- Use `ctypes.windll.user32.GetCursorPos` and `SetCursorPos` (or `pyautogui.move`) to apply the relative deltas continuously, avoiding screen edge boundary issues where absolute coordinates get stuck.

---

### User Interface
Expand the HUD to show Phase 2 debug information.

#### [MODIFY] [overlay.py](file:///c:/Users/legen/OneDrive/Desktop/ML%20Project/gesture_control_system/src/ui/overlay.py)
- Add a dedicated debug panel (which can be toggled or permanently visible based on a config flag) displaying:
  - Pinch Distance & Active Threshold
  - Smoothing Factor
  - Cursor Velocity
  - Deadzone State
  - Temporal Persistence Count / Confidence

## Verification Plan
1. **Motion Quality**: Run the system and observe cursor movement at slow speeds (should be highly stable/smooth) and high speeds (should be fast and responsive).
2. **Pinch Stability**: Perform pinch and drag actions near the threshold to verify the hysteresis prevents flickering.
3. **Deadzones & Jitter**: Hold the hand still and ensure the cursor does not jitter.
4. **Action Persistence**: Test rapid, accidental gestures and verify they are ignored unless held for the persistence window.
5. **Debug HUD**: Verify all new metrics are accurately reflecting the internal state in real-time.
