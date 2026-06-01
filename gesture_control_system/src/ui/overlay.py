import sys
from PyQt6.QtWidgets import QApplication, QWidget, QLabel, QVBoxLayout, QHBoxLayout, QFrame
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont

class HUDOverlay(QWidget):
    def __init__(self, state_queue):
        super().__init__()
        self.state_queue = state_queue
        
        # Transparent, frameless, and click-through
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool |
            Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # Position in top-right corner — slightly taller to fit new rows
        screen = QApplication.primaryScreen().geometry()
        self.setGeometry(screen.width() - 340, 40, 300, 440)
        
        # Main layout
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(main_layout)
        
        # Glassmorphic Container Card
        self.card = QFrame()
        self.card.setObjectName("container_card")
        self.card.setStyleSheet("""
            QFrame#container_card {
                background-color: rgba(20, 20, 25, 220);
                border: 2px solid rgba(0, 255, 255, 0.4);
                border-radius: 12px;
            }
        """)
        main_layout.addWidget(self.card)
        
        # Card internal layout
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(12)
        
        # 1. Header Row (Title & Mode Badge)
        header_layout = QHBoxLayout()
        
        title_label = QLabel("SPATIAL CONTROL")
        title_label.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        title_label.setStyleSheet("color: rgba(255, 255, 255, 0.4); letter-spacing: 1px; border: none; background: transparent;")
        
        self.mode_badge = QLabel("GLOBAL")
        self.mode_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.update_mode_badge("global")
        
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.mode_badge)
        card_layout.addLayout(header_layout)
        
        # Divider Line
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("background-color: rgba(255, 255, 255, 0.08); max-height: 1px; border: none;")
        card_layout.addWidget(divider)

        # 2. FSM State Row
        fsm_row = QHBoxLayout()
        fsm_lbl = QLabel("State:")
        fsm_lbl.setFont(QFont("Segoe UI", 10))
        fsm_lbl.setStyleSheet("color: rgba(255, 255, 255, 0.5); border: none; background: transparent;")
        
        self.fsm_val = QLabel("IDLE")
        self.fsm_val.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.fsm_val.setStyleSheet("color: #ff9500; border: none; background: transparent;")
        
        fsm_row.addWidget(fsm_lbl)
        fsm_row.addStretch()
        fsm_row.addWidget(self.fsm_val)
        card_layout.addLayout(fsm_row)
        
        # 3. Gesture Info Row (dominant hand)
        gesture_row = QHBoxLayout()
        gesture_lbl = QLabel("Gesture:")
        gesture_lbl.setFont(QFont("Segoe UI", 10))
        gesture_lbl.setStyleSheet("color: rgba(255, 255, 255, 0.5); border: none; background: transparent;")
        
        self.gesture_val = QLabel("None")
        self.gesture_val.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.gesture_val.setStyleSheet("color: #ffffff; border: none; background: transparent;")
        
        gesture_row.addWidget(gesture_lbl)
        gesture_row.addStretch()
        gesture_row.addWidget(self.gesture_val)
        card_layout.addLayout(gesture_row)
        
        # 4. Off-Hand Gesture Row (non-dominant hand) — NEW
        offhand_row = QHBoxLayout()
        offhand_lbl = QLabel("Off-Hand:")
        offhand_lbl.setFont(QFont("Segoe UI", 10))
        offhand_lbl.setStyleSheet("color: rgba(255, 255, 255, 0.5); border: none; background: transparent;")
        
        self.offhand_val = QLabel("None")
        self.offhand_val.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.offhand_val.setStyleSheet("color: rgba(255, 255, 255, 0.6); border: none; background: transparent;")
        
        offhand_row.addWidget(offhand_lbl)
        offhand_row.addStretch()
        offhand_row.addWidget(self.offhand_val)
        card_layout.addLayout(offhand_row)
        
        # 5. Modifier State Row — NEW
        modifier_row = QHBoxLayout()
        modifier_lbl = QLabel("Modifier:")
        modifier_lbl.setFont(QFont("Segoe UI", 10))
        modifier_lbl.setStyleSheet("color: rgba(255, 255, 255, 0.5); border: none; background: transparent;")
        
        self.modifier_val = QLabel("NONE")
        self.modifier_val.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.modifier_val.setStyleSheet("color: rgba(255, 255, 255, 0.3); border: none; background: transparent;")
        
        modifier_row.addWidget(modifier_lbl)
        modifier_row.addStretch()
        modifier_row.addWidget(self.modifier_val)
        card_layout.addLayout(modifier_row)
        
        # 6. Action Info Row
        action_row = QHBoxLayout()
        action_lbl = QLabel("Action:")
        action_lbl.setFont(QFont("Segoe UI", 10))
        action_lbl.setStyleSheet("color: rgba(255, 255, 255, 0.5); border: none; background: transparent;")
        
        self.action_val = QLabel("Idle")
        self.action_val.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.action_val.setStyleSheet("color: #00d2ff; border: none; background: transparent;")
        
        action_row.addWidget(action_lbl)
        action_row.addStretch()
        action_row.addWidget(self.action_val)
        card_layout.addLayout(action_row)
        
        # 7. Status Row
        status_layout = QHBoxLayout()
        status_layout.setSpacing(6)
        
        self.status_dot = QLabel()
        self.status_dot.setFixedSize(8, 8)
        self.status_dot.setStyleSheet("background-color: #8e8e93; border-radius: 4px; border: none;")
        
        self.status_txt = QLabel("Initializing")
        self.status_txt.setFont(QFont("Segoe UI", 9, QFont.Weight.Medium))
        self.status_txt.setStyleSheet("color: rgba(255, 255, 255, 0.5); border: none; background: transparent;")
        
        status_layout.addWidget(self.status_dot)
        status_layout.addWidget(self.status_txt)
        status_layout.addStretch()
        card_layout.addLayout(status_layout)
        
        # 8. Debug Panel
        self.debug_panel = QFrame()
        self.debug_panel.setStyleSheet("background-color: rgba(0, 0, 0, 0.3); border-radius: 8px;")
        debug_layout = QVBoxLayout(self.debug_panel)
        debug_layout.setContentsMargins(8, 8, 8, 8)
        debug_layout.setSpacing(4)
        
        self.debug_labels = {}
        debug_items = [
            ("Pinch Dist", "0.00"),
            ("Smoothing (\u03b1)", "0.00"),
            ("Velocity", "0.00"),
            ("Deadzone", "False"),
            ("Persistence", "0"),
            ("Inter-Hand Dist", "N/A")   # NEW
        ]
        
        for key, default in debug_items:
            row = QHBoxLayout()
            lbl = QLabel(f"{key}:")
            lbl.setFont(QFont("Segoe UI", 8))
            lbl.setStyleSheet("color: rgba(255, 255, 255, 0.4); border: none; background: transparent;")
            val = QLabel(default)
            val.setFont(QFont("Consolas", 8))
            val.setStyleSheet("color: #00ffcc; border: none; background: transparent;")
            row.addWidget(lbl)
            row.addStretch()
            row.addWidget(val)
            self.debug_labels[key] = val
            debug_layout.addLayout(row)
            
        card_layout.addWidget(self.debug_panel)
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_ui)
        self.timer.start(33)
        
        self.last_dispatched = "Idle"
        self.dispatched_timer = 0
        
    # Modifier state color mapping
    MODIFIER_COLORS = {
        "NONE": "rgba(255, 255, 255, 0.3)",
        "PRECISION_MODE": "#00d2ff",
        "RIGHT_CLICK_MOD": "#ff9500",
        "AXIS_LOCK": "#af52de",
        "HORIZONTAL_SCROLL": "#34c759",
        "UNDO_REDO_MOD": "#ff3b30",
    }
        
    def update_mode_badge(self, mode):
        mode_colors = {
            "global": {"bg": "rgba(0, 122, 255, 0.15)", "border": "rgba(0, 122, 255, 0.4)", "color": "#007aff"},
            "browser": {"bg": "rgba(175, 82, 222, 0.15)", "border": "rgba(175, 82, 222, 0.4)", "color": "#af52de"},
            "media": {"bg": "rgba(52, 199, 89, 0.15)", "border": "rgba(52, 199, 89, 0.4)", "color": "#34c759"},
            "presentation": {"bg": "rgba(255, 149, 0, 0.15)", "border": "rgba(255, 149, 0, 0.4)", "color": "#ff9500"},
            "ide": {"bg": "rgba(255, 45, 85, 0.15)", "border": "rgba(255, 45, 85, 0.4)", "color": "#ff2d55"},
            "file_manager": {"bg": "rgba(88, 86, 214, 0.15)", "border": "rgba(88, 86, 214, 0.4)", "color": "#5856d6"}
        }
        cfg = mode_colors.get(mode.lower(), mode_colors["global"])
        self.mode_badge.setText(mode.upper())
        self.mode_badge.setStyleSheet(f"""
            background-color: {cfg["bg"]};
            border: 1px solid {cfg["border"]};
            color: {cfg["color"]};
            border-radius: 6px;
            padding: 2px 8px;
            font-size: 10px;
            font-weight: bold;
        """)

    def update_ui(self):
        import queue
        try:
            while True:
                state = self.state_queue.get_nowait()
                if state:
                    mode = state.get('mode', 'global')
                    fsm_state = state.get('fsm_state', 'IDLE')
                    gesture = state.get('gesture', 'None')
                    conf = state.get('confidence', 0.0)
                    has_hand = state.get('has_hand', False)
                    action = state.get('dispatched_action')
                    
                    # Two-hand fields
                    non_dom_gesture = state.get('non_dominant_gesture', 'None')
                    non_dom_conf = state.get('non_dominant_confidence', 0.0)
                    modifier_state = state.get('modifier_state', 'NONE')
                    inter_hand_dist = state.get('inter_hand_distance')
                    
                    self.update_mode_badge(mode)
                    
                    # Update FSM state label
                    self.fsm_val.setText(fsm_state)
                    
                    # Handle temporary action display
                    if action:
                        self.last_dispatched = action.replace("_", " ").title()
                        self.dispatched_timer = 30 # Display action for ~1 second (30 frames)
                        
                    if self.dispatched_timer > 0:
                        self.dispatched_timer -= 1
                        self.action_val.setText(self.last_dispatched)
                    else:
                        if fsm_state == "DRAGGING":
                            self.action_val.setText("Dragging")
                        elif fsm_state == "SCROLL_MODE":
                            self.action_val.setText("Scrolling")
                        elif fsm_state == "CURSOR_MODE":
                            self.action_val.setText("Moving Cursor")
                        elif fsm_state == "ZOOM_MODE":
                            self.action_val.setText("Zooming")
                        elif fsm_state == "SYSTEM_PAUSE":
                            self.action_val.setText("PAUSED")
                        else:
                            self.action_val.setText("Idle")
                    
                    # Update off-hand gesture display
                    if non_dom_gesture != "None":
                        self.offhand_val.setText(f"{non_dom_gesture} ({non_dom_conf*100:.0f}%)")
                        self.offhand_val.setStyleSheet("color: #ffffff; border: none; background: transparent;")
                    else:
                        self.offhand_val.setText("None")
                        self.offhand_val.setStyleSheet("color: rgba(255, 255, 255, 0.3); border: none; background: transparent;")
                    
                    # Update modifier state display with color coding
                    self.modifier_val.setText(modifier_state.replace("_", " "))
                    mod_color = self.MODIFIER_COLORS.get(modifier_state, "rgba(255, 255, 255, 0.3)")
                    self.modifier_val.setStyleSheet(f"color: {mod_color}; border: none; background: transparent;")
                    
                    if not has_hand:
                        self.gesture_val.setText("None")
                        self.offhand_val.setText("None")
                        self.offhand_val.setStyleSheet("color: rgba(255, 255, 255, 0.3); border: none; background: transparent;")
                        self.modifier_val.setText("NONE")
                        self.modifier_val.setStyleSheet("color: rgba(255, 255, 255, 0.3); border: none; background: transparent;")
                        self.status_txt.setText("No Hand Detected")
                        self.status_dot.setStyleSheet("background-color: #8e8e93; border-radius: 4px; border: none;")
                        self.status_txt.setStyleSheet("color: rgba(255, 255, 255, 0.4); border: none; background: transparent;")
                    else:
                        if gesture != "None":
                            self.gesture_val.setText(f"{gesture} ({conf*100:.0f}%)")
                        else:
                            self.gesture_val.setText("None")
                            
                        # Set status dot based on state
                        if fsm_state == "SYSTEM_PAUSE":
                            self.status_txt.setText("SYSTEM PAUSED")
                            self.status_dot.setStyleSheet("background-color: #ff3b30; border-radius: 4px; border: none;")
                            self.status_txt.setStyleSheet("color: #ff3b30; font-weight: bold; border: none; background: transparent;")
                        elif fsm_state == "ZOOM_MODE":
                            self.status_txt.setText("ZOOM ACTIVE")
                            self.status_dot.setStyleSheet("background-color: #ffd700; border-radius: 4px; border: none;")
                            self.status_txt.setStyleSheet("color: #ffd700; font-weight: bold; border: none; background: transparent;")
                        elif fsm_state == "STANDBY":
                            self.status_txt.setText("TRACKING PAUSED")
                            self.status_dot.setStyleSheet("background-color: #ff9500; border-radius: 4px; border: none;")
                            self.status_txt.setStyleSheet("color: #ff9500; font-weight: bold; border: none; background: transparent;")
                        elif fsm_state == "LOCKED":
                            self.status_txt.setText("CURSOR LOCKED")
                            self.status_dot.setStyleSheet("background-color: #af52de; border-radius: 4px; border: none;")
                            self.status_txt.setStyleSheet("color: #af52de; font-weight: bold; border: none; background: transparent;")
                        elif fsm_state in ["PINCH_CLICK", "DRAGGING"]:
                            self.status_txt.setText("Pinch Active")
                            self.status_dot.setStyleSheet("background-color: #ff3b30; border-radius: 4px; border: none;")
                            self.status_txt.setStyleSheet("color: #ff3b30; border: none; background: transparent;")
                        else:
                            self.status_txt.setText("Tracking Active")
                            self.status_dot.setStyleSheet("background-color: #34c759; border-radius: 4px; border: none;")
                            self.status_txt.setStyleSheet("color: #34c759; border: none; background: transparent;")
                            
                    # Update Debug Info
                    pinch_dist = state.get('pinch_dist', 0.0)
                    smoothing = state.get('smoothing_alpha', 0.0)
                    vel = state.get('hand_velocity', 0.0)
                    deadzone = state.get('deadzone_active', False)
                    persist_count = state.get('persistence_count', 0)
                    
                    self.debug_labels["Pinch Dist"].setText(f"{pinch_dist:.3f}")
                    self.debug_labels["Smoothing (\u03b1)"].setText(f"{smoothing:.3f}")
                    self.debug_labels["Velocity"].setText(f"{vel:.4f}")
                    
                    if deadzone:
                        self.debug_labels["Deadzone"].setText("ACTIVE")
                        self.debug_labels["Deadzone"].setStyleSheet("color: #ff3b30; border: none; background: transparent;")
                    else:
                        self.debug_labels["Deadzone"].setText("Inactive")
                        self.debug_labels["Deadzone"].setStyleSheet("color: #34c759; border: none; background: transparent;")
                        
                    self.debug_labels["Persistence"].setText(f"{persist_count}")
                    
                    # Inter-hand distance debug
                    if inter_hand_dist is not None:
                        self.debug_labels["Inter-Hand Dist"].setText(f"{inter_hand_dist:.3f}")
                        self.debug_labels["Inter-Hand Dist"].setStyleSheet("color: #ffd700; border: none; background: transparent;")
                    else:
                        self.debug_labels["Inter-Hand Dist"].setText("N/A")
                        self.debug_labels["Inter-Hand Dist"].setStyleSheet("color: #00ffcc; border: none; background: transparent;")
                            
        except queue.Empty:
            pass
        except Exception:
            pass

def run_hud(state_queue):
    app = QApplication(sys.argv)
    hud = HUDOverlay(state_queue)
    hud.show()
    sys.exit(app.exec())
