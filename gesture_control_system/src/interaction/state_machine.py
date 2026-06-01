import time
from enum import Enum, auto

class FSMState(Enum):
    IDLE = auto()
    TRACKING = auto()
    CURSOR_MODE = auto()
    PINCH_CLICK = auto()
    DRAGGING = auto()
    SCROLL_MODE = auto()
    LOCKED = auto()
    STANDBY = auto()
    TRANSITION = auto()
    ZOOM_MODE = auto()
    SYSTEM_PAUSE = auto()

class ModifierState(Enum):
    NONE = auto()
    PRECISION_MODE = auto()
    RIGHT_CLICK_MOD = auto()
    AXIS_LOCK = auto()
    HORIZONTAL_SCROLL = auto()
    UNDO_REDO_MOD = auto()

class GestureStateMachine:
    def __init__(self, config):
        self.config = config
        self.state = FSMState.IDLE
        self.last_state_change_time = time.time()
        
        # Timing parameters
        timing = self.config.get('timing', {})
        self.debounce_time = timing.get('debounce_time', 0.15)
        self.hand_loss_timeout = timing.get('hand_loss_timeout', 0.3)
        self.pinch_click_max_dur = timing.get('pinch_click_max_dur', 0.2)
        self.hold_show_desktop = timing.get('hold_show_desktop', 1.0)
        self.hold_toggle_tracking = timing.get('hold_toggle_tracking', 1.5)
        
        # State tracking variables
        self.last_hand_seen_time = 0
        self.pinch_start_time = 0
        self.last_pinch_release_time = 0  # Grace period timestamp for click stability
        self.gesture_start_times = {}  # Track when a continuous gesture started
        
        self.current_gesture = "None"
        self.gesture_buffer = []
        self.persistence_frames = self.config.get('thresholds', {}).get('persistence_frames', 3)
        
        self.is_standby = False
        
        # Two-hand modifier state (updated every frame, no persistence)
        self.modifier_state = ModifierState.NONE

    def _compute_modifier_state(self, state_dict):
        """
        Compute modifier_state from non-dominant hand gesture every frame.
        No persistence requirement — instant, since it's a held pose.
        Returns True if a two-hand override state (ZOOM_MODE, SYSTEM_PAUSE) was triggered.
        """
        non_dom = state_dict.get("non_dominant_gesture", "None")
        dom = state_dict.get("dominant_gesture", state_dict.get("gesture", "None"))
        inter_dist = state_dict.get("inter_hand_distance")
        now = time.time()
        
        # --- Two-hand override states (highest priority) ---
        
        # SYSTEM_PAUSE: both hands Closed Fist — overrides everything
        if dom == "Closed Fist" and non_dom == "Closed Fist" and inter_dist is not None:
            self.modifier_state = ModifierState.NONE
            if self.state != FSMState.SYSTEM_PAUSE:
                self._transition_to(FSMState.SYSTEM_PAUSE, now)
            return True
        
        # ZOOM_MODE: both hands Index Point
        if dom == "Index Point" and non_dom == "Index Point" and inter_dist is not None:
            self.modifier_state = ModifierState.NONE
            if self.state != FSMState.ZOOM_MODE:
                self._transition_to(FSMState.ZOOM_MODE, now)
            return True
        
        # --- Exit two-hand override states if conditions no longer met ---
        if self.state == FSMState.SYSTEM_PAUSE:
            # Condition broken — return to IDLE
            self._transition_to(FSMState.IDLE, now)
            self.modifier_state = ModifierState.NONE
            return False
        
        if self.state == FSMState.ZOOM_MODE:
            # Condition broken — return to TRACKING
            self._transition_to(FSMState.TRACKING, now)
            self.modifier_state = ModifierState.NONE
            return False
        
        # --- Modifier from non-dominant hand (instant, no persistence) ---
        # UNDO_REDO_MOD: non-dominant Open Palm + dominant Closed Fist (checked first)
        if non_dom == "Open Palm" and dom == "Closed Fist":
            self.modifier_state = ModifierState.UNDO_REDO_MOD
        elif non_dom == "Open Palm":
            self.modifier_state = ModifierState.PRECISION_MODE
        elif non_dom == "Thumbs Up":
            self.modifier_state = ModifierState.RIGHT_CLICK_MOD
        elif non_dom == "V-Sign":
            self.modifier_state = ModifierState.AXIS_LOCK
        elif non_dom == "Index Point":
            self.modifier_state = ModifierState.HORIZONTAL_SCROLL
        else:
            self.modifier_state = ModifierState.NONE
        
        return False

    def process(self, state_dict):
        """
        Process incoming state dict from ML pipeline and update FSM state.
        Returns the new FSMState, and any actions to dispatch.
        """
        now = time.time()
        
        # Hand tracking status
        has_hand = state_dict.get('has_hand', False)
        if has_hand:
            self.last_hand_seen_time = now
        
        # --- Compute modifier state and check for two-hand overrides ---
        if has_hand:
            override = self._compute_modifier_state(state_dict)
            # Inject modifier_state into state_dict for dispatcher/overlay
            state_dict['modifier_state'] = self.modifier_state.name
            
            if override:
                # Two-hand override state active — skip normal FSM
                return self.state, None
            
            # If we're in SYSTEM_PAUSE or ZOOM_MODE but override returned False,
            # it means the condition just broke and we transitioned out.
            # Continue with normal FSM processing.
        else:
            self.modifier_state = ModifierState.NONE
            state_dict['modifier_state'] = self.modifier_state.name
        
        # Raw inputs
        raw_gesture_input = state_dict.get('gesture', 'None')
        pinch_type = state_dict.get('pinch_type', 'none') # 'none', 'left', 'right'
        
        # Action Persistence
        if raw_gesture_input.startswith("Swipe"):
            stable_gesture = raw_gesture_input
            self.gesture_buffer.clear()
        else:
            self.gesture_buffer.append(raw_gesture_input)
            if len(self.gesture_buffer) > self.persistence_frames:
                self.gesture_buffer.pop(0)
                
            if len(self.gesture_buffer) == self.persistence_frames and all(g == raw_gesture_input for g in self.gesture_buffer):
                stable_gesture = raw_gesture_input
            else:
                stable_gesture = self.current_gesture
                
        raw_gesture = stable_gesture
        state_dict['persistence_count'] = self.gesture_buffer.count(raw_gesture_input)
        
        # Update gesture hold times
        if raw_gesture != self.current_gesture:
            self.current_gesture = raw_gesture
            self.gesture_start_times[raw_gesture] = now
            
        gesture_hold_time = now - self.gesture_start_times.get(raw_gesture, now)

        # ---------------------------------------------------------
        # Pre-State Transitions (Global Toggles & Safeties)
        # ---------------------------------------------------------
        # Handle hand loss timeout
        if not has_hand and (now - self.last_hand_seen_time > self.hand_loss_timeout):
            if self.state != FSMState.IDLE:
                self._transition_to(FSMState.IDLE, now)
            return self.state, None

        if not has_hand:
            # Maintain current state briefly until timeout
            return self.state, None

        # Standby toggle via Open Palm hold is temporarily disabled
        # if raw_gesture == "Open Palm" and gesture_hold_time > self.hold_toggle_tracking:
        #     if not self.is_standby:
        #         self.is_standby = True
        #         self._transition_to(FSMState.STANDBY, now)
        #         # Reset hold time to prevent immediate toggle back
        #         self.gesture_start_times[raw_gesture] = now
        #     elif self.state == FSMState.STANDBY:
        #         self.is_standby = False
        #         self._transition_to(FSMState.TRACKING, now)
        #         self.gesture_start_times[raw_gesture] = now
        #     return self.state, None
        #
        # if self.is_standby or self.state == FSMState.STANDBY:
        #     return FSMState.STANDBY, None

        # Debounce (prevent rapid state oscillation)
        if now - self.last_state_change_time < self.debounce_time:
             # Exception: pinch actions (press/release/clicks) need to be fast and zero-latency to register clicks/double-clicks
             is_pinch_action = (
                 (self.state == FSMState.CURSOR_MODE and pinch_type in ['left', 'right']) or
                 (self.state in [FSMState.PINCH_CLICK, FSMState.DRAGGING] and pinch_type == 'none')
             )
             if not is_pinch_action:
                 return self.state, None

        # ---------------------------------------------------------
        # State Machine Logic
        # ---------------------------------------------------------
        dispatched_action = None

        if self.state == FSMState.IDLE:
            if has_hand:
                self._transition_to(FSMState.TRACKING, now)

        elif self.state == FSMState.TRACKING:
            if raw_gesture == "Index Point":
                self._transition_to(FSMState.CURSOR_MODE, now)
            elif raw_gesture == "V-Sign":
                self._transition_to(FSMState.SCROLL_MODE, now)
            elif raw_gesture == "Closed Fist":
                self._transition_to(FSMState.LOCKED, now)
            elif raw_gesture == "Thumbs Up" and gesture_hold_time > self.hold_show_desktop:
                dispatched_action = "show_desktop"
                self.gesture_start_times[raw_gesture] = now # Reset
            elif raw_gesture in ["Swipe Up", "Swipe Down", "Swipe Left", "Swipe Right"]:
                # Let dispatcher handle it directly, stay in tracking
                dispatched_action = raw_gesture
                self.gesture_start_times[raw_gesture] = now # Reset

        elif self.state == FSMState.CURSOR_MODE:
            if pinch_type == 'left':
                self.pinch_start_time = now
                self._transition_to(FSMState.PINCH_CLICK, now)
            elif pinch_type == 'right':
                # Right click is a discrete action, return to tracking/cursor
                dispatched_action = "right_click"
                self.gesture_start_times[raw_gesture] = now # Reset
            elif raw_gesture != "Index Point":
                 # Only drop back to TRACKING if we are outside the click/double-click grace period
                 if now - self.last_pinch_release_time > 0.4:
                     self._transition_to(FSMState.TRACKING, now)

        elif self.state == FSMState.PINCH_CLICK:
            if pinch_type == 'none':
                # Released quickly -> Click
                dispatched_action = "left_click"
                self.last_pinch_release_time = now
                self._transition_to(FSMState.CURSOR_MODE, now)
            elif now - self.pinch_start_time > self.pinch_click_max_dur:
                # Held long enough -> Drag
                dispatched_action = "drag_start"
                self._transition_to(FSMState.DRAGGING, now)

        elif self.state == FSMState.DRAGGING:
            if pinch_type == 'none':
                dispatched_action = "drag_stop"
                self.last_pinch_release_time = now
                self._transition_to(FSMState.CURSOR_MODE, now)

        elif self.state == FSMState.SCROLL_MODE:
            if raw_gesture != "V-Sign":
                self._transition_to(FSMState.TRACKING, now)

        elif self.state == FSMState.LOCKED:
            if raw_gesture != "Closed Fist":
                self._transition_to(FSMState.TRACKING, now)

        return self.state, dispatched_action

    def _transition_to(self, new_state, now):
        self.state = new_state
        self.last_state_change_time = now
