import pyautogui
import platform
import time
import ctypes
from src.interaction.context import ContextManager

# Disable fail-safe to avoid exceptions when hitting screen edges
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0  # Eliminate PyAutoGUI's default 100ms pause after every action for zero-latency execution

# Windows mouse_event constants for zoom
MOUSEEVENTF_WHEEL = 0x0800

class ActionDispatcher:
    """
    Dispatches OS commands based on FSM states and discrete actions.
    Uses ctypes on Windows for zero-latency cursor movement.
    Supports two-hand modifier states for precision, axis lock, zoom, etc.
    """
    def __init__(self, config):
        self.config = config
        self.context = ContextManager()
        self.screen_width, self.screen_height = pyautogui.size()
        self.os_type = platform.system()
        
        if self.os_type == "Windows":
            self.user32 = ctypes.windll.user32
            
        self.action_cooldowns = {}
        self.default_cooldown = self.config.get('interaction', {}).get('action_cooldown', 0.5)
        
        # Scroll state
        self.scroll_anchor = None
        self.scroll_speed_mult = self.config.get('interaction', {}).get('scroll_speed_multiplier', 15.0)
        self.scroll_deadzone = self.config.get('interaction', {}).get('scroll_deadzone', 0.05)
        
        # Two-hand config
        two_hand_cfg = self.config.get('two_hand', {})
        self.zoom_sensitivity = two_hand_cfg.get('zoom_sensitivity', 1.5)
        self.precision_divisor = two_hand_cfg.get('precision_mode_divisor', 4.0)
        
        # Precision mode state
        self.prev_effective_x = None
        self.prev_effective_y = None
        
        # Zoom state
        self.prev_inter_hand_distance = None
        
        # Axis lock state
        self.axis_lock_direction = None  # 'H' or 'V'
        self.drag_start_x = None
        self.drag_start_y = None
        
        # Undo/Redo state
        self.undo_redo_fist_frames = 0
        self.hold_threshold = self.config.get('thresholds', {}).get('persistence_frames', 3)
        self.prev_dominant_gesture = "None"
        
        # Double-click helper state
        self.last_left_click_time = 0
        self.last_left_click_x = 0
        self.last_left_click_y = 0
        
    def move_cursor(self, target_x, target_y):
        """Move cursor with zero-latency using absolute mapping coordinates."""
        if target_x is None or target_y is None:
            return

        target_x = int(max(0, min(self.screen_width - 1, target_x)))
        target_y = int(max(0, min(self.screen_height - 1, target_y)))

        if self.os_type == "Windows":
            self.user32.SetCursorPos(target_x, target_y)
        else:
            pyautogui.moveTo(target_x, target_y, _pause=False)
            
    def check_cooldown(self, action_name):
        now = time.time()
        last_time = self.action_cooldowns.get(action_name, 0)
        if now - last_time > self.default_cooldown:
            self.action_cooldowns[action_name] = now
            return True
        return False

    def _apply_precision_mode(self, target_x, target_y):
        """
        Slow cursor movement by precision_divisor.
        Interpolates effective position toward raw target at 1/divisor rate.
        """
        if self.prev_effective_x is None or self.prev_effective_y is None:
            self.prev_effective_x = target_x
            self.prev_effective_y = target_y
            return target_x, target_y
        
        effective_x = self.prev_effective_x + (target_x - self.prev_effective_x) / self.precision_divisor
        effective_y = self.prev_effective_y + (target_y - self.prev_effective_y) / self.precision_divisor
        
        self.prev_effective_x = effective_x
        self.prev_effective_y = effective_y
        return effective_x, effective_y
    
    def _apply_axis_lock(self, target_x, target_y):
        """
        Clamp movement to the axis with the larger initial delta.
        """
        if self.drag_start_x is None or self.drag_start_y is None:
            self.drag_start_x = target_x
            self.drag_start_y = target_y
            return target_x, target_y
        
        if self.axis_lock_direction is None:
            # Determine dominant axis from initial movement
            dx = abs(target_x - self.drag_start_x)
            dy = abs(target_y - self.drag_start_y)
            # Wait for a meaningful delta before locking
            if dx > 5 or dy > 5:
                self.axis_lock_direction = 'H' if dx >= dy else 'V'
        
        if self.axis_lock_direction == 'H':
            return target_x, self.drag_start_y
        elif self.axis_lock_direction == 'V':
            return self.drag_start_x, target_y
        
        return target_x, target_y

    def process_fsm_output(self, fsm_state, action, state_dict):
        """
        Receives the FSM state and any discrete action that was triggered.
        Executes the corresponding OS actions.
        """
        if state_dict is None:
            return

        now = time.time()
        state_name = fsm_state.name
        modifier = state_dict.get('modifier_state', 'NONE')
        
        # --- SYSTEM_PAUSE: skip all dispatch entirely ---
        if state_name == "SYSTEM_PAUSE":
            self.scroll_anchor = None
            self.prev_inter_hand_distance = None
            return
        
        # --- Handle undo/redo fist tracking ---
        dom_gesture = state_dict.get('dominant_gesture', state_dict.get('gesture', 'None'))
        if modifier == "UNDO_REDO_MOD":
            if dom_gesture == "Closed Fist":
                self.undo_redo_fist_frames += 1
            elif self.prev_dominant_gesture == "Closed Fist" and dom_gesture != "Closed Fist":
                # Fist just released while in UNDO_REDO_MOD
                if self.check_cooldown("undo_redo"):
                    if self.undo_redo_fist_frames < self.hold_threshold:
                        # Brief fist → Ctrl+Z (Undo)
                        pyautogui.hotkey('ctrl', 'z')
                        print("[Dispatcher] Undo/Redo: Ctrl+Z (Undo)")
                    else:
                        # Held fist → Ctrl+Y (Redo)
                        pyautogui.hotkey('ctrl', 'y')
                        print("[Dispatcher] Undo/Redo: Ctrl+Y (Redo)")
                self.undo_redo_fist_frames = 0
        else:
            self.undo_redo_fist_frames = 0
        self.prev_dominant_gesture = dom_gesture
        
        # Extract absolute cursor coordinates
        target_x = state_dict.get("target_x")
        target_y = state_dict.get("target_y")
        
        # Handle FSM States
        if state_name == "CURSOR_MODE":
            if modifier == "PRECISION_MODE":
                target_x, target_y = self._apply_precision_mode(target_x, target_y)
            else:
                # Reset precision tracking when not in precision mode
                self.prev_effective_x = None
                self.prev_effective_y = None
            self.move_cursor(target_x, target_y)
            self.scroll_anchor = None
            # Reset axis lock when not dragging
            self.axis_lock_direction = None
            self.drag_start_x = None
            self.drag_start_y = None
            
        elif state_name == "DRAGGING":
            if modifier == "AXIS_LOCK":
                target_x, target_y = self._apply_axis_lock(target_x, target_y)
            elif modifier == "PRECISION_MODE":
                target_x, target_y = self._apply_precision_mode(target_x, target_y)
            else:
                # Reset axis lock state when modifier not active
                self.axis_lock_direction = None
                self.drag_start_x = None
                self.drag_start_y = None
                self.prev_effective_x = None
                self.prev_effective_y = None
            self.move_cursor(target_x, target_y)
            self.scroll_anchor = None
            
        elif state_name == "SCROLL_MODE":
            # Anchor-based scroll: store the first target_y as baseline,
            # compute displacement each frame and map to scroll ticks.
            if self.scroll_anchor is None:
                self.scroll_anchor = target_y
            displacement = (self.scroll_anchor - target_y) / self.screen_height
            if abs(displacement) > self.scroll_deadzone:
                scroll_amt = int(displacement * self.scroll_speed_mult)
                if scroll_amt != 0:
                    if modifier == "HORIZONTAL_SCROLL":
                        pyautogui.hscroll(scroll_amt)
                    else:
                        pyautogui.scroll(scroll_amt)
                        
        elif state_name == "ZOOM_MODE":
            # Map inter-hand distance delta to scroll wheel (zoom)
            inter_dist = state_dict.get("inter_hand_distance")
            if inter_dist is not None:
                if self.prev_inter_hand_distance is not None:
                    delta = inter_dist - self.prev_inter_hand_distance
                    # Scale delta to wheel units (120 = one notch)
                    wheel_amount = int(delta * 120 * self.zoom_sensitivity * 10)
                    if wheel_amount != 0 and self.os_type == "Windows":
                        # Use ctypes mouse_event for wheel
                        self.user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, wheel_amount, 0)
                    elif wheel_amount != 0:
                        pyautogui.scroll(wheel_amount // 120)
                self.prev_inter_hand_distance = inter_dist
            else:
                self.prev_inter_hand_distance = None
                
        else:
            self.scroll_anchor = None
            self.prev_inter_hand_distance = None
            # Reset precision state when leaving cursor/drag modes
            self.prev_effective_x = None
            self.prev_effective_y = None

        # Handle Explicit Actions from FSM
        if action:
            self.execute_action(action, state_dict)
            
    def execute_action(self, action, state_dict):
        """
        Executes OS commands based on the action name.
        Uses context to resolve ambiguous actions (like Swipes).
        """
        mode = self.context.get_active_mode()
        modifier = state_dict.get('modifier_state', 'NONE')
        
        # Hardcoded primitive actions
        if action == "left_click":
            if modifier == "RIGHT_CLICK_MOD":
                # Right-click modifier active → emit right-click instead
                pyautogui.click(button='right')
                print("[Dispatcher] Modifier: left_click → right_click")
            else:
                now = time.time()
                # Get current actual cursor position
                current_x, current_y = pyautogui.position()
                
                # Check if this is a double-click candidate
                double_click_time = 0.5  # standard double click time window (seconds)
                double_click_dist = 40.0  # max pixels hand can drift
                
                is_double_click = False
                if now - self.last_left_click_time < double_click_time:
                    import math
                    dist = math.hypot(current_x - self.last_left_click_x, current_y - self.last_left_click_y)
                    if dist < double_click_dist:
                        # Snap cursor back to the first click location to guarantee OS registers double-click
                        self.move_cursor(self.last_left_click_x, self.last_left_click_y)
                        is_double_click = True
                        print(f"[Dispatcher] Double-click drift protection: Snapped back {dist:.1f}px to ({self.last_left_click_x}, {self.last_left_click_y})")
                
                # Perform the click
                pyautogui.click()
                
                # Record click location and time
                if is_double_click:
                    # Reset so a third rapid click isn't snapped to the first
                    self.last_left_click_time = 0
                else:
                    self.last_left_click_time = now
                    self.last_left_click_x = current_x
                    self.last_left_click_y = current_y
            return
        elif action == "right_click":
            if self.check_cooldown("right_click"):
                pyautogui.click(button='right')
            return
        elif action == "drag_start":
            # Record start position for axis lock
            self.drag_start_x = state_dict.get("target_x")
            self.drag_start_y = state_dict.get("target_y")
            self.axis_lock_direction = None
            pyautogui.mouseDown()
            return
        elif action == "drag_stop":
            pyautogui.mouseUp()
            # Reset axis lock
            self.axis_lock_direction = None
            self.drag_start_x = None
            self.drag_start_y = None
            return
        elif action == "show_desktop":
            if self.check_cooldown("show_desktop"):
                pyautogui.hotkey('win', 'd')
            return
            
        # Resolve mapped actions via config based on current mode
        mappings = self.config.get('mappings', {})
        mode_map = mappings.get(mode, mappings.get('global', {}))
        
        # If the action is a raw gesture (like "Swipe Up"), map it to a command
        # Check specific mode first, fallback to global
        mapped_command = mode_map.get(action)
        if not mapped_command and mode != 'global':
            mapped_command = mappings.get('global', {}).get(action)
            
        command = mapped_command if mapped_command else action
        
        if not self.check_cooldown(command):
            return
            
        print(f"[Dispatcher] Mode: {mode} | Action: {action} -> Executing: {command}")
        
        if command == "volume_up":
            pyautogui.press('volumeup')
        elif command == "volume_down":
            pyautogui.press('volumedown')
        elif command == "play_pause":
            pyautogui.press('playpause')
        elif command == "browser_back":
            pyautogui.hotkey('alt', 'left')
        elif command == "browser_forward":
            pyautogui.hotkey('alt', 'right')
        elif command == "prev_slide":
            pyautogui.press('left')
        elif command == "next_slide":
            pyautogui.press('right')
