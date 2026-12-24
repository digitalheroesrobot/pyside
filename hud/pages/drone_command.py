"""AEROS drone command and vehicle-awareness page.

The page is safe to embed in another PySide6 application. All displayed flight
values and command responses are simulated until a vehicle adapter is connected.
"""
import math

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from hud.components import Drone3DView, HudButton, StatusPill, TelemetryCard


class DroneCommandPage(QWidget):
    """Three-column ground-control dashboard with an embedded GLB vehicle viewer."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tick = 0
        self._elapsed = 0.0
        self._armed = False
        self._altitude = 0.0
        self._forward = 0.0
        self._lateral = 0.0
        self._yaw_rate = 0.0
        self._heading = 127.0
        self._vertical_speed = 0.0
        self._flight_mode = "LANDED"
        self._keys_down = set()
        self._buttons_down = set()
        self._build_ui()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for child in self.findChildren(QWidget):
            child.installEventFilter(self)
            if isinstance(child, HudButton):
                child.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_demo)
        self.timer.start(33)  # ~30 Hz simulation

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            key = event.key()
            keys = {Qt.Key.Key_W, Qt.Key.Key_A, Qt.Key.Key_S, Qt.Key.Key_D, Qt.Key.Key_Up, Qt.Key.Key_Left, Qt.Key.Key_Down, Qt.Key.Key_Right}
            if key in keys:
                if event.type() == QEvent.Type.KeyPress: self._keys_down.add(key)
                else: self._keys_down.discard(key)
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def _panel(self, title, subtitle=None):
        frame = QFrame()
        frame.setObjectName("Panel")
        box = QVBoxLayout(frame)
        box.setContentsMargins(13, 11, 13, 11)
        box.setSpacing(9)

        heading = QHBoxLayout()
        label = QLabel(title.upper())
        label.setObjectName("PanelTitle")
        heading.addWidget(label)
        heading.addStretch()
        if subtitle:
            meta = QLabel(subtitle.upper())
            meta.setStyleSheet("color:#557384;font-size:8px;font-weight:800;letter-spacing:1px;")
            heading.addWidget(meta)
        box.addLayout(heading)
        return frame, box

    @staticmethod
    def _eyebrow(text):
        label = QLabel(text.upper())
        label.setObjectName("Eyebrow")
        return label

    @staticmethod
    def _value_label(text, color="#eaf4f7", size=17):
        label = QLabel(text)
        label.setStyleSheet(
            f"color:{color};font-size:{size}px;font-weight:800;"
            "font-family:'Inter','Segoe UI',sans-serif;"
        )
        return label

    def _metric(self, title, value, unit, accent="#eaf4f7"):
        frame = QFrame()
        frame.setObjectName("MetricTile")
        frame.setStyleSheet(
            "QFrame#MetricTile{background:#101d28;border:1px solid #203746;border-radius:6px;}"
        )
        box = QVBoxLayout(frame)
        box.setContentsMargins(10, 8, 10, 8)
        box.setSpacing(3)
        name = QLabel(title.upper())
        name.setStyleSheet("color:#718b9b;font-size:8px;font-weight:800;letter-spacing:1.2px;")
        row = QHBoxLayout()
        number = self._value_label(value, accent, 20)
        suffix = QLabel(unit)
        suffix.setStyleSheet("color:#7893a5;font-size:9px;font-weight:700;")
        row.addWidget(number)
        row.addWidget(suffix)
        row.addStretch()
        box.addWidget(name)
        box.addLayout(row)
        return frame, number

    def _status_row(self, name, value, state="good"):
        row = QHBoxLayout()
        label = QLabel(name.upper())
        label.setStyleSheet("color:#8ba1ae;font-size:9px;font-weight:700;letter-spacing:.6px;")
        color = {"good": "#55dfc7", "warn": "#f0c56b", "bad": "#f17d8d"}.get(state, "#8ba1ae")
        result = QLabel(value.upper())
        result.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        result.setStyleSheet(f"color:{color};font-size:9px;font-weight:800;")
        row.addWidget(label)
        row.addStretch()
        row.addWidget(result)
        return row, result

    def _build_ui(self):
        self.setObjectName("DroneCommandPage")
        self.setStyleSheet("""
            QWidget#DroneCommandPage { background:#080d13; }
            QFrame#Panel { background:#0d151e; border:1px solid #233744; border-radius:8px; }
            QFrame#MetricTile { background:#101d28; border:1px solid #203746; border-radius:6px; }
            QSlider:vertical { min-width:18px; }
            QSlider::groove:vertical { width:4px; background:#263946; border-radius:2px; }
            QSlider::handle:vertical { background:#4ce0d3; height:14px; margin:0 -5px; border-radius:6px; }
        """)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(10)

        # Command header
        header = QHBoxLayout()
        brand = QLabel("AEROS")
        brand.setStyleSheet("color:#55e0d3;font-size:22px;font-weight:900;letter-spacing:3px;")
        header.addWidget(brand)
        slash = QLabel("/")
        slash.setStyleSheet("color:#3b5968;font-size:20px;font-weight:300;")
        header.addWidget(slash)
        title = QLabel("GROUND CONTROL")
        title.setStyleSheet("color:#e6f1f5;font-size:14px;font-weight:800;letter-spacing:2px;")
        header.addWidget(title)
        header.addStretch()
        self.vehicle_pill = StatusPill("SIMULATION", "warning")
        self.link = StatusPill("LINK ONLINE", "online")
        self.gps = StatusPill("GPS 3D FIX", "online")
        header.addWidget(self.vehicle_pill)
        header.addWidget(self.link)
        header.addWidget(self.gps)
        outer.addLayout(header)

        # Thin operational context line
        context = QHBoxLayout()
        context.addWidget(self._eyebrow("ACTIVE VEHICLE"))
        vehicle = QLabel("UAV-01  /  MULTIROTOR PLATFORM")
        vehicle.setStyleSheet("color:#a9c0cb;font-size:9px;font-weight:800;letter-spacing:1px;")
        context.addWidget(vehicle)
        context.addSpacing(18)
        context.addWidget(self._eyebrow("MISSION"))
        mission = QLabel("HOLD POSITION  ·  MANUAL SUPERVISION")
        mission.setStyleSheet("color:#55d9ce;font-size:9px;font-weight:800;letter-spacing:.8px;")
        context.addWidget(mission)
        context.addStretch()
        self.clock_label = QLabel("UPTIME  00:00:00")
        self.clock_label.setStyleSheet("color:#6e8999;font-size:9px;font-weight:700;letter-spacing:1px;")
        context.addWidget(self.clock_label)
        outer.addLayout(context)

        # Three-column mission workspace
        workspace = QHBoxLayout()
        workspace.setSpacing(10)
        outer.addLayout(workspace, 1)

        # LEFT: flight state and telemetry
        left = QVBoxLayout()
        left.setSpacing(9)
        workspace.addLayout(left, 0)

        flight_panel, flight_box = self._panel("Flight telemetry", "Live feed")
        flight_grid = QGridLayout()
        flight_grid.setSpacing(7)
        self.alt_tile, self.alt_value = self._metric("Altitude", "024.8", "M")
        self.speed_tile, self.speed_value = self._metric("Ground speed", "08.4", "M/S", "#55dfd1")
        self.vspeed_tile, self.vspeed_value = self._metric("Vertical speed", "+0.2", "M/S")
        self.heading_tile, self.heading_value = self._metric("Heading", "127", "DEG")
        flight_grid.addWidget(self.alt_tile, 0, 0)
        flight_grid.addWidget(self.speed_tile, 0, 1)
        flight_grid.addWidget(self.vspeed_tile, 1, 0)
        flight_grid.addWidget(self.heading_tile, 1, 1)
        flight_box.addLayout(flight_grid)
        self.battery = TelemetryCard("Battery reserve", "86", "%")
        self.battery.set_progress(86)
        flight_box.addWidget(self.battery)
        left.addWidget(flight_panel)

        position_panel, position_box = self._panel("Navigation", "GNSS")
        self.lat_value = self._value_label("34.0522° N", "#dceaf0", 14)
        self.lon_value = self._value_label("118.2437° W", "#dceaf0", 14)
        position_box.addWidget(self._eyebrow("LATITUDE"))
        position_box.addWidget(self.lat_value)
        position_box.addSpacing(3)
        position_box.addWidget(self._eyebrow("LONGITUDE"))
        position_box.addWidget(self.lon_value)
        position_box.addSpacing(5)
        self.link_quality = TelemetryCard("Link quality", "98", "%")
        self.link_quality.set_progress(98)
        position_box.addWidget(self.link_quality)
        left.addWidget(position_panel)
        left.addStretch(1)

        # CENTER: hero 3D model and attitude overlay
        center = QVBoxLayout()
        center.setSpacing(8)
        workspace.addLayout(center, 1)

        center_header = QHBoxLayout()
        center_header.addWidget(self._eyebrow("VEHICLE VISUALIZATION  /  3D MODEL"))
        center_header.addStretch()
        self.attitude = QLabel("ROLL  +0.8°    PITCH  -1.2°    YAW  127.0°")
        self.attitude.setStyleSheet("color:#55dfd1;font-size:9px;font-weight:800;letter-spacing:.7px;")
        center_header.addWidget(self.attitude)
        center.addLayout(center_header)

        self.viewer = Drone3DView()
        self.viewer.setMinimumWidth(420)
        self.viewer.setMinimumHeight(360)
        center.addWidget(self.viewer, 1)

        bottom_metrics = QHBoxLayout()
        self.mode_pill = StatusPill("FLIGHT MODE  /  POS HOLD", "online")
        self.sat_pill = StatusPill("18 SATELLITES", "online")
        self.imu_pill = StatusPill("IMU NOMINAL", "online")
        bottom_metrics.addWidget(self.mode_pill)
        bottom_metrics.addWidget(self.sat_pill)
        bottom_metrics.addWidget(self.imu_pill)
        bottom_metrics.addStretch()
        center.addLayout(bottom_metrics)

        # RIGHT: command controls and subsystem health
        right = QVBoxLayout()
        right.setSpacing(9)
        workspace.addLayout(right, 0)

        control_panel, control_box = self._panel("Vehicle commands", "Simulation")
        self.arm = HudButton("ARM MOTORS", "primary")
        self.arm.setMinimumHeight(38)
        self.arm.clicked.connect(self._toggle_arm)
        control_box.addWidget(self.arm)

        self.takeoff_button = HudButton("TAKE OFF  /  2.0 M", "primary")
        self.takeoff_button.clicked.connect(self._takeoff)
        control_box.addWidget(self.takeoff_button)
        self.land_button = HudButton("LAND")
        self.land_button.clicked.connect(self._land)
        control_box.addWidget(self.land_button)
        self.rtl_button = HudButton("RETURN TO HOME")
        self.rtl_button.clicked.connect(self._return_home)
        control_box.addWidget(self.rtl_button)
        control_box.addWidget(self._eyebrow("FLIGHT MOVEMENT"))
        movement_grid = QGridLayout()
        self.move_buttons = {}
        for caption, row, col, action in [
            ("FORWARD",0,1,"forward"),("LEFT",1,0,"left"),("HOVER",1,1,"hover"),
            ("RIGHT",1,2,"right"),("BACK",2,1,"back"),("YAW ↶",3,0,"yaw_left"),
            ("DOWN",3,1,"down"),("YAW ↷",3,2,"yaw_right"),("UP",4,1,"up")]:
            button = HudButton(caption)
            button.setMinimumHeight(29)
            if action == "hover":
                button.clicked.connect(lambda checked=False, a=action: self._move(a))
            else:
                button.pressed.connect(lambda a=action: self._start_button_move(a))
                button.released.connect(lambda a=action: self._stop_button_move(a))
            movement_grid.addWidget(button,row,col)
            self.move_buttons[action]=button
        control_box.addLayout(movement_grid)
        right.addWidget(control_panel)

        manual_panel, manual_box = self._panel("Manual input", "Throttle")
        throttle_row = QHBoxLayout()
        self.throttle = QSlider(Qt.Orientation.Vertical)
        self.throttle.setRange(0, 100)
        self.throttle.setValue(42)
        self.throttle.setMinimumHeight(105)
        self.throttle.setTickPosition(QSlider.TickPosition.TicksBothSides)
        self.throttle.setTickInterval(25)
        throttle_row.addWidget(self.throttle, 0, Qt.AlignmentFlag.AlignHCenter)
        throttle_info = QVBoxLayout()
        throttle_info.addWidget(self._eyebrow("THROTTLE"))
        self.throttle_value = self._value_label("42%", "#55dfd1", 25)
        throttle_info.addWidget(self.throttle_value)
        throttle_info.addWidget(QLabel("SIMULATED INPUT"))
        throttle_info.addStretch()
        throttle_row.addLayout(throttle_info, 1)
        manual_box.addLayout(throttle_row)
        self.throttle.valueChanged.connect(self._set_throttle)
        right.addWidget(manual_panel)

        health_panel, health_box = self._panel("Subsystem health", "Status")
        health_box.addLayout(self._status_row("GNSS receiver", "NOMINAL")[0])
        health_box.addLayout(self._status_row("IMU", "NOMINAL")[0])
        health_box.addLayout(self._status_row("Flight controller", "NOMINAL")[0])
        health_box.addLayout(self._status_row("ESC telemetry", "NOMINAL")[0])
        health_box.addLayout(self._status_row("Battery monitor", "NOMINAL")[0])
        right.addWidget(health_panel)
        right.addStretch(1)

        # Persistent system footer
        footer = QFrame()
        footer.setStyleSheet(
            "QFrame{background:#0c171f;border:1px solid #203744;border-radius:6px;}"
        )
        footer_box = QHBoxLayout(footer)
        footer_box.setContentsMargins(12, 7, 12, 7)
        footer_box.setSpacing(10)
        indicator = QLabel("●")
        indicator.setStyleSheet("color:#f0c56b;font-size:11px;")
        footer_box.addWidget(indicator)
        self.notice = QLabel(
            "SIMULATION DATA  ·  NO PHYSICAL VEHICLE CONNECTED  ·  COMMANDS ARE NOT SENT TO A DRONE"
        )
        self.notice.setStyleSheet("color:#a6bac5;font-size:9px;font-weight:800;letter-spacing:.5px;")
        footer_box.addWidget(self.notice, 1)
        self.update_label = QLabel("WASD / ARROWS  ·  HOLD TO FLY")
        self.update_label.setStyleSheet("color:#587686;font-size:8px;font-weight:800;letter-spacing:1px;")
        footer_box.addWidget(self.update_label)
        outer.addWidget(footer)

    def _set_notice(self, text):
        self.notice.setText(text.upper())

    def _toggle_arm(self):
        self._armed = not self._armed
        if not self._armed:
            self._keys_down.clear()
            self._buttons_down.clear()
            self._altitude = 0.0
            self._vertical_speed = 0.0
            self._flight_mode = "LANDED"
            self._forward = self._lateral = self._yaw_rate = 0.0
        self.arm.setText("DISARM MOTORS" if self._armed else "ARM MOTORS")
        self.arm.setObjectName("DangerButton" if self._armed else "PrimaryButton")
        self.arm.style().unpolish(self.arm)
        self.arm.style().polish(self.arm)
        self.vehicle_pill.setText("SIM / ARMED" if self._armed else "SIMULATION")
        self.vehicle_pill.set_state("warning" if self._armed else "neutral")
        self._set_notice("SIMULATION ARMED" if self._armed else "SIMULATION DISARMED")
        self._sync_viewer()

    def _set_throttle(self, value):
        self.throttle_value.setText(f"{value}%")
        self._sync_viewer()

    def _takeoff(self):
        if not self._armed:
            self._set_notice("ARM MOTORS FIRST")
            return
        self._flight_mode = "TAKEOFF"
        self._vertical_speed = 0.9
        self._set_notice("TAKEOFF / CLIMBING TO 2.0 M")
        self._sync_viewer()

    def _land(self):
        if self._armed:
            self._flight_mode = "LANDING"
            self._vertical_speed = -0.65
            self._set_notice("LANDING / SIMULATED DESCENT")
            self._sync_viewer()

    def _return_home(self):
        if self._armed:
            self._flight_mode = "RETURN HOME"
            self._forward, self._lateral = -0.5, 0.0
            self._set_notice("RETURNING TO HOME")
            self._sync_viewer()

    def _move(self, action):
        if action == "hover":
            self._keys_down.clear()
            self._buttons_down.clear()
            self._forward = self._lateral = self._yaw_rate = self._vertical_speed = 0.0
            self._flight_mode = "HOVER"
            self._set_notice("HOVER / POSITION HOLD")
            return
        if not self._armed:
            self._set_notice("ARM MOTORS FIRST")
            return
        if self._altitude < 0.15 and action not in ("up",):
            self._set_notice("TAKE OFF BEFORE MOVING")
            return
        power = max(0.15, self.throttle.value()/100.0)
        self._forward = self._lateral = self._yaw_rate = self._vertical_speed = 0.0
        if action == "forward": self._forward = power
        elif action == "back": self._forward = -power
        elif action == "left": self._lateral = -power
        elif action == "right": self._lateral = power
        elif action == "yaw_left": self._yaw_rate = -65*power
        elif action == "yaw_right": self._yaw_rate = 65*power
        elif action == "up": self._vertical_speed = .8*power
        elif action == "down": self._vertical_speed = -.8*power
        self._flight_mode = "MANUAL"
        self._set_notice("SIMULATION / "+action.upper())
        self._sync_viewer()

    def _start_button_move(self, action):
        if not self._armed:
            self._set_notice("ARM MOTORS FIRST")
            return
        if self._altitude < 0.15 and action not in ("up",):
            self._set_notice("TAKE OFF BEFORE MOVING")
            return
        self._buttons_down.add(action)
        self._flight_mode = "MANUAL"
        self._set_notice("HOLD / " + action.upper())

    def _stop_button_move(self, action):
        self._buttons_down.discard(action)

    def _sync_viewer(self):
        if hasattr(self, "viewer") and hasattr(self.viewer, "set_flight_state"):
            self.viewer.set_flight_state({
                "armed": self._armed, "throttle": self.throttle.value()/100.0,
                "altitude": self._altitude, "forward": self._forward,
                "lateral": self._lateral, "yaw": self._heading})

    def _update_demo(self):
        dt = 0.033
        self._tick += 1
        self._elapsed += dt
        t = self._tick
        if self._armed:
            self._altitude = max(0.0, min(30.0, self._altitude + self._vertical_speed * dt))
            self._heading = (self._heading + self._yaw_rate * dt) % 360
            key_forward = int(Qt.Key.Key_W in self._keys_down or Qt.Key.Key_Up in self._keys_down or "forward" in self._buttons_down) - int(Qt.Key.Key_S in self._keys_down or Qt.Key.Key_Down in self._keys_down or "back" in self._buttons_down)
            key_lateral = int(Qt.Key.Key_D in self._keys_down or Qt.Key.Key_Right in self._keys_down or "right" in self._buttons_down) - int(Qt.Key.Key_A in self._keys_down or Qt.Key.Key_Left in self._keys_down or "left" in self._buttons_down)
            key_yaw = int("yaw_right" in self._buttons_down) - int("yaw_left" in self._buttons_down)
            key_vertical = int("up" in self._buttons_down) - int("down" in self._buttons_down)
            if self._altitude > 0.15 and (key_forward or key_lateral):
                magnitude = math.hypot(key_forward, key_lateral)
                scale = max(0.15, self.throttle.value() / 100.0) / max(1.0, magnitude)
                self._forward, self._lateral = key_forward * scale, key_lateral * scale
                self._flight_mode = "MANUAL"
            elif not (key_forward or key_lateral):
                self._forward = self._lateral = 0.0
            if key_yaw:
                self._yaw_rate = key_yaw * 65 * max(0.15, self.throttle.value() / 100.0)
            elif self._flight_mode == "MANUAL":
                self._yaw_rate = 0.0
            if key_vertical:
                self._vertical_speed = key_vertical * .8 * max(0.15, self.throttle.value() / 100.0)
                self._flight_mode = "MANUAL"
            elif self._flight_mode == "MANUAL":
                self._vertical_speed = 0.0
            if self._flight_mode == "TAKEOFF" and self._altitude >= 2.0:
                self._altitude, self._vertical_speed, self._flight_mode = 2.0, 0.0, "HOVER"
            elif self._flight_mode == "LANDING" and self._altitude <= 0:
                self._altitude, self._vertical_speed, self._flight_mode = 0.0, 0.0, "LANDED"
                self._forward = self._lateral = 0.0
        altitude = self._altitude
        speed = math.hypot(self._forward, self._lateral) * 5.0
        vertical_speed = self._vertical_speed
        yaw = self._heading
        battery = max(0, 100 - int(self._elapsed // 180))
        if t % 6:
            if t % 3 == 0:
                self._sync_viewer()
            return

        self.alt_value.setText(f"{altitude:05.1f}")
        self.speed_value.setText(f"{speed:04.1f}")
        self.vspeed_value.setText(f"{vertical_speed:+04.1f}")
        self.heading_value.setText(f"{yaw:03.0f}")
        self.battery.set_value(str(battery))
        self.battery.set_progress(battery)
        self.attitude.setText(
            f"ROLL  {0.8 * math.sin(t / 4):+04.1f}°    "
            f"PITCH  {-1.2 * math.cos(t / 5):+04.1f}°    YAW  {yaw:05.1f}°"
        )
        seconds = int(self._elapsed)
        self.clock_label.setText(f"UPTIME  {seconds // 3600:02d}:{(seconds // 60) % 60:02d}:{seconds % 60:02d}")
        self.mode_pill.setText("FLIGHT MODE / "+self._flight_mode)
        self._sync_viewer()
