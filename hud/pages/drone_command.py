"""AEROS drone command and vehicle-awareness page.

The page is safe to embed in another PySide6 application. All displayed flight
values and command responses are simulated until a vehicle adapter is connected.
"""

import math
import base64

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSlider,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from hud.components import Drone3DView, HudButton, StatusPill
from hud.widgets.panels import EyebrowLabel, MetricTile, StatusRow, ValueLabel, HudPanel
from hud.widgets.primary_flight_display import PrimaryFlightDisplay
from hud.widgets.vehicle_position_display import VehiclePositionDisplay
from hud.widgets.battery_status_display import BatteryStatusWidget
from hud.simulation.quadrotor import QuadrotorSimulator
from hud.simulation.flight_controller import PositionHoldController
from hud.simulation.environment import BatteryModel
from hud.simulation.sensors import SensorSuite
from hud.simulation.ekf import ErrorStateEKF


class DroneCommandPage(QWidget):
    """Three-column ground-control dashboard with an embedded GLB vehicle viewer."""

    flightTelemetryUpdated = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.simulator = QuadrotorSimulator()
        self.battery_model = BatteryModel(capacity_ah=5.0, initial_soc=0.86)
        self.sensor_suite = SensorSuite(seed=17)
        self.navigation_ekf = ErrorStateEKF()
        self._sensor_substep = 0
        self._latest_acceleration_enu = (0.0, 0.0, 0.0)
        self._battery_state = self.battery_model.update(0.35, 0.005)
        self._telemetry_labels = {}
        self.flight_controller = PositionHoldController(self.simulator)
        self.flight_controller.capture_home(self.simulator.state)
        self._tick = 0
        self._elapsed = 0.0
        self._armed = False
        self._altitude = 0.0
        self._forward = 0.0
        self._lateral = 0.0
        self._yaw_rate = 0.0
        self._heading = 0.0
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
        self._fpv_request_pending = False
        self._fpv_timer = QTimer(self)
        self._fpv_timer.timeout.connect(self._request_fpv_frame)
        self._fpv_timer.start(
            66
        )  # ~15 FPS FPV preview; flight simulation remains 30 Hz

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            key = event.key()
            keys = {
                Qt.Key.Key_W,
                Qt.Key.Key_A,
                Qt.Key.Key_S,
                Qt.Key.Key_D,
                Qt.Key.Key_Up,
                Qt.Key.Key_Left,
                Qt.Key.Key_Down,
                Qt.Key.Key_Right,
            }
            if key in keys:
                if event.type() == QEvent.Type.KeyPress:
                    self._keys_down.add(key)
                else:
                    self._keys_down.discard(key)
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def _request_fpv_frame(self):
        """Fetch one FPV frame at a time to prevent JavaScript callback backlog."""
        if self._fpv_request_pending:
            return
        if hasattr(self, "viewer") and hasattr(self.viewer, "web"):
            self._fpv_request_pending = True
            self.viewer.web.page().runJavaScript(
                "window.captureFpvFrame ? window.captureFpvFrame() : null",
                self._apply_fpv_frame,
            )

    def _apply_fpv_frame(self, data_url):
        self._fpv_request_pending = False
        if not isinstance(data_url, str) or not data_url.startswith("data:image/"):
            return
        try:
            encoded = data_url.split(",", 1)[1]
            image = QImage()
            if image.loadFromData(base64.b64decode(encoded)):
                self.pfd.set_camera_frame(image)
        except (ValueError, IndexError):
            return

    def _panel(self, title, subtitle=None):
        panel = HudPanel(title, subtitle, self, margins=(13, 11, 13, 11), spacing=9)
        return panel, panel.content_layout

    @staticmethod
    def _eyebrow(text):
        return EyebrowLabel(text)

    @staticmethod
    def _value_label(text, color="#eaf4f7", size=17):
        return ValueLabel(text, color, size)

    def _metric(self, title, value, unit, accent="#eaf4f7"):
        tile = MetricTile(title, value, unit, accent, self)
        return tile, tile.value_label

    @staticmethod
    def _status_row(name, value, state="good"):
        row = QHBoxLayout()
        status = StatusRow(name, value, state)
        row.addWidget(status)
        return row, status.value_label

    def _build_ui(self):
        self.setObjectName("DroneCommandPage")
        self.setStyleSheet("""
            QWidget#DroneCommandPage { background:#070d14; }
            QFrame#Panel {
                background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #101d28,stop:1 #0a141d);
                border:1px solid #203b49;
                border-radius:10px;
            }
            QFrame#MetricTile {
                background:#101f2a;
                border:1px solid #25404d;
                border-radius:7px;
            }
            QFrame#MetricTile:hover { border-color:#397a7b; }
            QSlider:vertical { min-width:18px; }
            QSlider::groove:vertical { width:4px; background:#263946; border-radius:2px; }
            QSlider::handle:vertical { background:#4ce0d3; height:14px; margin:0 -5px; border-radius:6px; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        root.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        outer = QVBoxLayout(content)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(10)

        # Flight-deck masthead
        header = QHBoxLayout()
        header.setSpacing(10)
        brand_mark = QLabel("A")
        brand_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_mark.setFixedSize(38, 38)
        brand_mark.setStyleSheet(
            "color:#061216;background:#55e0d3;border-radius:9px;"
            "font-size:21px;font-weight:1000;"
        )
        header.addWidget(brand_mark)
        brand_block = QVBoxLayout()
        brand_block.setSpacing(0)
        brand = QLabel("AEROS")
        brand.setStyleSheet(
            "color:#65e8dc;font-size:22px;font-weight:1000;letter-spacing:3px;"
        )
        brand_block.addWidget(brand)
        brand_subtitle = QLabel("UNMANNED FLIGHT SYSTEMS")
        brand_subtitle.setStyleSheet(
            "color:#668493;font-size:8px;font-weight:800;letter-spacing:1.8px;"
        )
        brand_block.addWidget(brand_subtitle)
        header.addLayout(brand_block)
        separator = QFrame()
        separator.setFixedWidth(1)
        separator.setFixedHeight(34)
        separator.setStyleSheet("background:#294552;border:0;")
        header.addWidget(separator)
        title_block = QVBoxLayout()
        title_block.setSpacing(1)
        title = QLabel("FLIGHT DECK")
        title.setStyleSheet(
            "color:#edf7fa;font-size:15px;font-weight:900;letter-spacing:2.2px;"
        )
        title_block.addWidget(title)
        title_subtitle = QLabel("REAL-TIME VEHICLE AWARENESS  /  SIMULATION PROFILE")
        title_subtitle.setStyleSheet(
            "color:#708b9a;font-size:8px;font-weight:700;letter-spacing:1px;"
        )
        title_block.addWidget(title_subtitle)
        header.addLayout(title_block)
        header.addStretch()
        self.vehicle_pill = StatusPill("SIMULATION", "warning")
        self.link = StatusPill("SIM DATA ACTIVE", "warning")
        self.gps = StatusPill("GNSS MODEL", "neutral")
        header.addWidget(self.vehicle_pill)
        header.addWidget(self.link)
        header.addWidget(self.gps)
        self.battery = BatteryStatusWidget()
        header.addWidget(self.battery)
        outer.addLayout(header)

        # Persistent operational context
        context_frame = QFrame()
        context_frame.setStyleSheet(
            "QFrame{background:#0b1721;border:1px solid #1d3543;border-radius:7px;}"
        )
        context = QHBoxLayout(context_frame)
        context.setContentsMargins(12, 7, 12, 7)
        context.setSpacing(9)
        context.addWidget(self._eyebrow("VEHICLE"))
        vehicle = QLabel("UAV-01  /  MULTIROTOR")
        vehicle.setStyleSheet(
            "color:#c2d5de;font-size:9px;font-weight:900;letter-spacing:1px;"
        )
        context.addWidget(vehicle)
        context.addSpacing(18)
        context.addWidget(self._eyebrow("MISSION PROFILE"))
        mission = QLabel("POSITION HOLD  ·  MANUAL SUPERVISION")
        mission.setStyleSheet(
            "color:#55d9ce;font-size:9px;font-weight:900;letter-spacing:.8px;"
        )
        context.addWidget(mission)
        context.addStretch()
        context.addWidget(self._eyebrow("SESSION"))
        self.clock_label = QLabel("00:00:00")
        self.clock_label.setStyleSheet(
            "color:#e1f0f4;font-size:10px;font-weight:900;letter-spacing:1px;"
        )
        context.addWidget(self.clock_label)
        outer.addWidget(context_frame)

        # Three-column mission workspace
        workspace = QHBoxLayout()
        workspace.setSpacing(10)
        outer.addLayout(workspace, 1)

        # LEFT: flight state and telemetry
        left = QVBoxLayout()
        left.setSpacing(9)
        workspace.addLayout(left, 0)

        flight_panel, flight_box = self._panel(
            "Primary flight data", "PFD / SIMULATED AIR DATA"
        )
        self.pfd = PrimaryFlightDisplay()
        flight_box.addWidget(self.pfd)
        left.addWidget(flight_panel)

        position_panel, position_box = self._panel(
            "Vehicle position", "WORLD FRAME / X FORWARD · Y RIGHT · Z UP"
        )
        self.position_display = VehiclePositionDisplay()
        position_box.addWidget(self.position_display)
        left.addWidget(position_panel)
        left.addStretch(1)

        # CENTER: hero 3D model and attitude overlay
        center = QVBoxLayout()
        center.setSpacing(8)
        workspace.addLayout(center, 1)

        center_header = QHBoxLayout()
        center_header.addWidget(self._eyebrow("LIVE VEHICLE  /  ATTITUDE & AIRFRAME"))
        center_header.addStretch()
        self.attitude = QLabel("ROLL  +0.8°    PITCH  -1.2°    YAW  127.0°")
        self.attitude.setStyleSheet(
            "color:#55dfd1;font-size:9px;font-weight:800;letter-spacing:.7px;"
        )
        center_header.addWidget(self.attitude)
        center.addLayout(center_header)

        self.viewer = Drone3DView()
        self.viewer.setMinimumWidth(420)
        self.viewer.setMinimumHeight(360)
        center.addWidget(self.viewer, 1)

        bottom_metrics = QHBoxLayout()
        self.mode_pill = StatusPill("FLIGHT MODE  /  POS HOLD", "online")
        self.sat_pill = StatusPill("GNSS SIMULATED", "neutral")
        self.imu_pill = StatusPill("IMU / EKF ACTIVE", "online")
        bottom_metrics.addWidget(self.mode_pill)
        bottom_metrics.addWidget(self.sat_pill)
        bottom_metrics.addWidget(self.imu_pill)
        bottom_metrics.addStretch()
        center.addLayout(bottom_metrics)

        # RIGHT: command controls and subsystem health
        right = QVBoxLayout()
        right.setSpacing(9)
        workspace.addLayout(right, 0)

        control_panel, control_box = self._panel("Flight commands", "SIMULATED")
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
            ("FORWARD", 0, 1, "forward"),
            ("LEFT", 1, 0, "left"),
            ("HOVER", 1, 1, "hover"),
            ("RIGHT", 1, 2, "right"),
            ("BACK", 2, 1, "back"),
            ("YAW ↶", 3, 0, "yaw_left"),
            ("DOWN", 3, 1, "down"),
            ("YAW ↷", 3, 2, "yaw_right"),
            ("UP", 4, 1, "up"),
        ]:
            button = HudButton(caption)
            button.setMinimumHeight(29)
            if action == "hover":
                button.clicked.connect(lambda checked=False, a=action: self._move(a))
            else:
                button.pressed.connect(lambda a=action: self._start_button_move(a))
                button.released.connect(lambda a=action: self._stop_button_move(a))
            movement_grid.addWidget(button, row, col)
            self.move_buttons[action] = button
        control_box.addLayout(movement_grid)
        right.addWidget(control_panel)

        manual_panel, manual_box = self._panel("Pilot input", "THROTTLE")
        throttle_row = QHBoxLayout()
        self.throttle = QSlider(Qt.Orientation.Vertical)
        self.throttle.setRange(0, 100)
        self.throttle.setValue(62)
        self.throttle.setMinimumHeight(105)
        self.throttle.setTickPosition(QSlider.TickPosition.TicksBothSides)
        self.throttle.setTickInterval(25)
        throttle_row.addWidget(self.throttle, 0, Qt.AlignmentFlag.AlignHCenter)
        throttle_info = QVBoxLayout()
        throttle_info.addWidget(self._eyebrow("THROTTLE"))
        self.throttle_value = self._value_label("62%", "#55dfd1", 25)
        throttle_info.addWidget(self.throttle_value)
        throttle_info.addWidget(QLabel("SIMULATED INPUT"))
        throttle_info.addStretch()
        throttle_row.addLayout(throttle_info, 1)
        manual_box.addLayout(throttle_row)
        self.throttle.valueChanged.connect(self._set_throttle)
        right.addWidget(manual_panel)

        health_panel, health_box = self._panel("System integrity", "HEALTH")
        health_box.addLayout(self._status_row("GNSS sensor model", "ACTIVE")[0])
        health_box.addLayout(self._status_row("IMU sensor model", "ACTIVE")[0])
        health_box.addLayout(self._status_row("EKF estimator", "ACTIVE")[0])
        health_box.addLayout(self._status_row("Motor dynamics model", "ACTIVE")[0])
        health_box.addLayout(self._status_row("Battery model", "ACTIVE")[0])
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
        self.notice.setStyleSheet(
            "color:#a6bac5;font-size:9px;font-weight:800;letter-spacing:.5px;"
        )
        footer_box.addWidget(self.notice, 1)
        self.update_label = QLabel("WASD / ARROWS  ·  HOLD TO FLY")
        self.update_label.setStyleSheet(
            "color:#587686;font-size:8px;font-weight:800;letter-spacing:1px;"
        )
        footer_box.addWidget(self.update_label)
        self._build_engineering_telemetry(outer)
        outer.addWidget(footer)

    def _build_engineering_telemetry(self, outer):
        """Create live readouts for the simulated vehicle's engineering data."""
        heading = QHBoxLayout()
        heading.addWidget(
            self._eyebrow("ENGINEERING TELEMETRY / LIVE SENSOR & MODEL OUTPUTS")
        )
        heading.addStretch(1)
        source = QLabel("SIMULATED MEASUREMENTS  ·  SI UNITS")
        source.setStyleSheet(
            "color:#e4bd70;font-size:8px;font-weight:800;letter-spacing:1px;"
        )
        heading.addWidget(source)
        outer.addLayout(heading)

        panels = QGridLayout()
        panels.setSpacing(9)
        definitions = [
            (
                "IMU & ATTITUDE",
                [
                    ("gyro", "GYROSCOPE XYZ", "rad/s"),
                    ("accel", "ACCELEROMETER XYZ", "m/s²"),
                    ("body_rates", "BODY ANGULAR RATE", "rad/s"),
                    ("attitude", "ROLL / PITCH / YAW", "deg"),
                    ("mag", "MAGNETOMETER XYZ", "model units"),
                    ("linear_accel", "WORLD LINEAR ACCELERATION", "m/s²"),
                    ("quaternion", "ATTITUDE QUATERNION WXYZ", ""),
                ],
            ),
            (
                "NAVIGATION & ESTIMATION",
                [
                    ("gnss_pos", "GNSS POSITION ENU", "m"),
                    ("gnss_vel", "GNSS VELOCITY ENU", "m/s"),
                    ("state_vel", "SIMULATED VEHICLE VELOCITY ENU", "m/s"),
                    ("baro_alt", "BAROMETER ALTITUDE", "m"),
                    ("ekf_pos", "EKF POSITION ENU", "m"),
                    ("ekf_vel", "EKF VELOCITY ENU", "m/s"),
                    ("ekf_pos_std", "EKF POSITION 1σ XYZ", "m"),
                    ("ekf_vel_std", "EKF VELOCITY 1σ XYZ", "m/s"),
                    ("ekf_attitude", "EKF ESTIMATED ROLL / PITCH / YAW", "deg"),
                    ("ekf_att_std", "EKF ATTITUDE 1σ XYZ", "rad"),
                    ("accel_bias", "ESTIMATED ACCEL BIAS XYZ", "m/s²"),
                    ("gyro_bias", "ESTIMATED GYRO BIAS XYZ", "rad/s"),
                ],
            ),
            (
                "PROPULSION & ELECTRICAL",
                [
                    ("motor_rpm", "MOTOR RPM 1 / 2 / 3 / 4", "rpm"),
                    ("motor_thrust", "MOTOR THRUST 1 / 2 / 3 / 4", "N"),
                    ("total_thrust", "TOTAL ROTOR THRUST", "N"),
                    ("control", "THROTTLE / ROLL / PITCH", "normalized"),
                    ("yaw_command", "YAW RATE COMMAND", "rad/s"),
                    ("battery_voltage", "BATTERY TERMINAL VOLTAGE", "V"),
                    ("battery_current", "BATTERY CURRENT", "A"),
                    ("battery_power", "ELECTRICAL POWER", "W"),
                    ("battery_remaining", "ESTIMATED REMAINING TIME", "min"),
                ],
            ),
        ]
        for col, (title, entries) in enumerate(definitions):
            panel, box = self._panel(title, "UPDATED AT HUD RATE")
            grid = QGridLayout()
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(8)
            for index, (key, label, unit) in enumerate(entries):
                cell = QVBoxLayout()
                cell.setSpacing(2)
                name = QLabel(label)
                name.setStyleSheet(
                    "color:#7895a3;font-size:8px;font-weight:800;letter-spacing:.5px;"
                )
                value = QLabel("--")
                value.setStyleSheet(
                    "color:#e5f2f5;font-size:11px;font-weight:800;font-family:'Consolas','DejaVu Sans Mono',monospace;"
                )
                value.setTextInteractionFlags(
                    Qt.TextInteractionFlag.TextSelectableByMouse
                )
                cell.addWidget(name)
                cell.addWidget(value)
                if unit:
                    unit_label = QLabel(unit)
                    unit_label.setStyleSheet("color:#587584;font-size:8px;")
                    cell.addWidget(unit_label)
                grid.addLayout(cell, index // 2, index % 2)
                self._telemetry_labels[key] = value
            box.addLayout(grid)
            panels.addWidget(panel, 0, col)
        outer.addLayout(panels)

    def _set_telemetry(self, key, value):
        label = self._telemetry_labels.get(key)
        if label is not None:
            label.setText(str(value))

    def _update_engineering_telemetry(self, state, observation, battery_state):
        """Publish the latest sensor samples, estimator state and plant outputs."""

        def fmt3(values, precision=3):
            return "  ".join(f"{v:+.{precision}f}" for v in values)

        snapshot = self.navigation_ekf.snapshot()
        imu = observation["imu"]
        self._set_telemetry("gyro", fmt3(imu["gyro_rad_s"], 4))
        self._set_telemetry("accel", fmt3(imu["accel_m_s2"], 3))
        self._set_telemetry("body_rates", fmt3(state.body_rates, 4))
        self._set_telemetry(
            "attitude", fmt3(tuple(math.degrees(v) for v in state.euler), 2)
        )
        self._set_telemetry("mag", fmt3(observation["magnetometer"]["field_body"], 4))
        self._set_telemetry("linear_accel", fmt3(self._latest_acceleration_enu, 3))
        self._set_telemetry("quaternion", fmt3(snapshot["quaternion_wxyz"], 5))
        self._set_telemetry("gnss_pos", fmt3(observation["gnss"]["position_enu_m"], 2))
        self._set_telemetry(
            "gnss_vel", fmt3(observation["gnss"]["velocity_enu_m_s"], 3)
        )
        self._set_telemetry("state_vel", fmt3(state.velocity, 3))
        self._set_telemetry(
            "baro_alt", f"{observation['barometer']['altitude_m']:+.3f}"
        )
        self._set_telemetry("ekf_pos", fmt3(snapshot["position_enu_m"], 3))
        self._set_telemetry("ekf_vel", fmt3(snapshot["velocity_enu_m_s"], 3))
        self._set_telemetry(
            "ekf_attitude",
            fmt3(tuple(math.degrees(v) for v in snapshot["euler_rad"]), 2),
        )
        self._set_telemetry("ekf_pos_std", fmt3(snapshot["position_std_m"], 3))
        self._set_telemetry("ekf_vel_std", fmt3(snapshot["velocity_std_m_s"], 3))
        self._set_telemetry("ekf_att_std", fmt3(snapshot["attitude_std_rad"], 4))
        self._set_telemetry("accel_bias", fmt3(snapshot["accel_bias_m_s2"], 4))
        self._set_telemetry("gyro_bias", fmt3(snapshot["gyro_bias_rad_s"], 5))
        rpm = tuple(omega * 60.0 / (2.0 * math.pi) for omega in state.motor_omega)
        self._set_telemetry("motor_rpm", fmt3(rpm, 0))
        self._set_telemetry("motor_thrust", fmt3(state.motor_thrust, 3))
        self._set_telemetry("total_thrust", f"{sum(state.motor_thrust):.3f}")
        command = self.simulator.command
        self._set_telemetry(
            "control",
            f"{command['throttle']:.3f} / {command['roll']:+.3f} / {command['pitch']:+.3f}",
        )
        self._set_telemetry("yaw_command", f"{command['yaw_rate']:+.4f}")
        self._set_telemetry(
            "battery_voltage", f"{battery_state.terminal_voltage_v:.3f}"
        )
        self._set_telemetry("battery_current", f"{battery_state.current_a:.3f}")
        self._set_telemetry("battery_power", f"{battery_state.power_w:.2f}")
        remaining = battery_state.remaining_time_s
        self._set_telemetry(
            "battery_remaining",
            "--" if not math.isfinite(remaining) else f"{remaining / 60.0:.1f}",
        )

    def _set_notice(self, text):
        self.notice.setText(text.upper())

    def _toggle_arm(self):
        self._armed = not self._armed
        self.simulator.arm(self._armed)
        if self._armed:
            self.flight_controller.capture_home(self.simulator.state)
        if not self._armed:
            self.flight_controller.mode = "IDLE"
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
        self.flight_controller.takeoff(self.simulator.state, 2.0)
        self._flight_mode = "TAKEOFF"
        self._vertical_speed = 0.0
        self._set_notice("TAKEOFF / CLIMBING TO 2.0 M")
        self._sync_viewer()

    def _land(self):
        if self._armed:
            self.flight_controller.land(self.simulator.state)
            self._flight_mode = "LANDING"
            self._vertical_speed = 0.0
            self._set_notice("LANDING / SIMULATED DESCENT")
            self._sync_viewer()

    def _return_home(self):
        if self._armed:
            self.flight_controller.return_home(self.simulator.state, 2.0)
            self._flight_mode = "RETURN HOME"
            self._forward, self._lateral = 0.0, 0.0
            self._set_notice("RETURNING TO HOME")
            self._sync_viewer()

    def _move(self, action):
        if action == "hover":
            self._keys_down.clear()
            self._buttons_down.clear()
            self._forward = self._lateral = self._yaw_rate = self._vertical_speed = 0.0
            self.flight_controller.hold_current(self.simulator.state)
            self._flight_mode = "HOVER"
            self._set_notice("HOVER / POSITION HOLD")
            return
        if not self._armed:
            self._set_notice("ARM MOTORS FIRST")
            return
        if self._altitude < 0.15 and action not in ("up",):
            self._set_notice("TAKE OFF BEFORE MOVING")
            return
        power = max(0.15, self.throttle.value() / 100.0)
        self._forward = self._lateral = self._yaw_rate = self._vertical_speed = 0.0
        if action == "forward":
            self._forward = power
        elif action == "back":
            self._forward = -power
        elif action == "left":
            self._lateral = -power
        elif action == "right":
            self._lateral = power
        elif action == "yaw_left":
            self._yaw_rate = -65 * power
        elif action == "yaw_right":
            self._yaw_rate = 65 * power
        elif action == "up":
            self._vertical_speed = 0.8 * power
        elif action == "down":
            self._vertical_speed = -0.8 * power
        self._flight_mode = "MANUAL"
        self._set_notice("SIMULATION / " + action.upper())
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

    def current_telemetry(self):
        """Return a consistent snapshot of the current simulated vehicle state."""
        state = self.simulator.state
        return {
            "position": tuple(state.position),
            "velocity": tuple(state.velocity),
            "euler": tuple(state.euler),
            "motor_omega": tuple(state.motor_omega),
            "motor_thrust": tuple(state.motor_thrust),
            "max_rotor_speed": float(self.simulator.p.max_rotor_speed),
            "electrical": {
                "voltage_v": float(self._battery_state.terminal_voltage_v),
                "current_a": float(self._battery_state.current_a),
                "power_w": float(self._battery_state.power_w),
            },
            "armed": self._armed,
            "flight_mode": self._flight_mode,
            "throttle_percent": self.throttle.value()
            if hasattr(self, "throttle")
            else 0,
            "battery_percent": 100.0 * self.battery_model.state_of_charge,
        }

    def _sync_viewer(self, state=None):
        if hasattr(self, "viewer") and hasattr(self.viewer, "set_flight_state"):
            s = state if state is not None else self.simulator.state
            self.viewer.set_flight_state(
                {
                    "armed": self._armed,
                    "throttle": self.throttle.value() / 100.0,
                    "physics": True,
                    "position": s.position,
                    "velocity": s.velocity,
                    "euler": s.euler,
                    "motor_omega": s.motor_omega,
                    "yaw": math.degrees(s.euler[2]) % 360,
                }
            )

    def _update_demo(self):
        frame_dt = 1.0 / 30.0
        self._tick += 1
        self._elapsed += frame_dt
        if self._armed:
            forward = int(
                Qt.Key.Key_W in self._keys_down
                or Qt.Key.Key_Up in self._keys_down
                or "forward" in self._buttons_down
            ) - int(
                Qt.Key.Key_S in self._keys_down
                or Qt.Key.Key_Down in self._keys_down
                or "back" in self._buttons_down
            )
            right = int(
                Qt.Key.Key_A in self._keys_down
                or Qt.Key.Key_Right in self._keys_down
                or "right" in self._buttons_down
            ) - int(
                Qt.Key.Key_D in self._keys_down
                or Qt.Key.Key_Left in self._keys_down
                or "left" in self._buttons_down
            )
            yaw_input = int("yaw_right" in self._buttons_down) - int(
                "yaw_left" in self._buttons_down
            )
            vertical = int("up" in self._buttons_down) - int(
                "down" in self._buttons_down
            )
            if self._flight_mode in ("TAKEOFF", "LANDING", "RETURN HOME"):
                output = self.flight_controller.update(self.simulator.state, frame_dt)
                if (
                    self._flight_mode == "TAKEOFF"
                    and self.simulator.state.position[2] >= 1.95
                ):
                    self.flight_controller.hold_current(self.simulator.state)
                    self._flight_mode = "HOVER"
                if self._flight_mode == "RETURN HOME" and output.reached_home:
                    self._flight_mode = "LANDING"
                if (
                    self._flight_mode == "LANDING"
                    and self.simulator.state.position[2] <= 0.035
                    and abs(self.simulator.state.velocity[2]) <= 0.12
                ):
                    self._flight_mode = "LANDED"
                    self._armed = False
                    self.simulator.arm(False)
                    self.flight_controller.mode = "IDLE"
                    self.arm.setText("ARM MOTORS")
                self.simulator.set_command(
                    output.throttle,
                    roll=output.roll,
                    pitch=output.pitch,
                    yaw_rate=output.yaw_rate,
                )
            elif forward or right or yaw_input or vertical:
                self._flight_mode = "MANUAL"
                self.flight_controller.mode = "MANUAL"
                throttle = self.throttle.value() / 100.0
                if vertical:
                    throttle = max(0.0, min(1.0, throttle + vertical * 0.12))
                self.simulator.set_command(
                    throttle,
                    roll=-right * 0.65,
                    pitch=forward * 0.65,
                    yaw_rate=yaw_input * 0.8,
                )
            else:
                if self._flight_mode == "MANUAL":
                    self.flight_controller.hold_current(self.simulator.state)
                    self._flight_mode = "HOVER"
                output = self.flight_controller.update(self.simulator.state, frame_dt)
                self.simulator.set_command(
                    output.throttle,
                    roll=output.roll,
                    pitch=output.pitch,
                    yaw_rate=output.yaw_rate,
                )
        else:
            self.simulator.set_command(0.0)

        # Fixed 200 Hz physics; the HUD and renderer remain decoupled at ~30 Hz.
        for _ in range(7):
            previous_velocity = tuple(self.simulator.state.velocity)
            state = self.simulator.step(0.005)
            measured_acceleration = tuple(
                (state.velocity[i] - previous_velocity[i]) / 0.005 for i in range(3)
            )
            observation = self.sensor_suite.sample(
                state, measured_acceleration, dt=0.005
            )
            self._latest_acceleration_enu = measured_acceleration
            imu = observation["imu"]
            self.navigation_ekf.propagate(imu["gyro_rad_s"], imu["accel_m_s2"], 0.005)
            self.navigation_ekf.update_magnetometer(
                observation["magnetometer"]["field_body"]
            )
            self._sensor_substep += 1
            if self._sensor_substep % 20 == 0:
                self.navigation_ekf.update_barometer(
                    observation["barometer"]["altitude_m"]
                )
            if self._sensor_substep % 40 == 0:
                self.navigation_ekf.update_gnss(
                    observation["gnss"]["position_enu_m"],
                    observation["gnss"]["velocity_enu_m_s"],
                )
            # Educational current approximation: electronics baseline plus
            # cubic rotor-speed load. It is not a calibrated motor/ESC model.
            motor_load = sum(
                (omega / self.simulator.p.max_rotor_speed) ** 3
                for omega in state.motor_omega
            )
            current_a = 0.35 + 5.0 * motor_load
            self._battery_state = self.battery_model.update(current_a, 0.005)
        self._altitude = state.position[2]
        self._heading = math.degrees(state.euler[2]) % 360
        self._forward, self._lateral, self._vertical_speed = state.velocity
        speed = math.hypot(state.velocity[0], state.velocity[1])
        battery = round(100.0 * self.battery_model.state_of_charge)
        # Publish the same simulator-state snapshot to the 3D model and PFD.
        # EKF estimates remain available separately in Engineering Telemetry.
        roll, pitch, yaw = (math.degrees(v) for v in state.euler)
        self.pfd.set_flight_data(
            roll=roll,
            pitch=pitch,
            heading=self._heading,
            ground_speed=speed,
            altitude=self._altitude,
            vertical_speed=self._vertical_speed,
            armed=self._armed,
            flight_mode=self._flight_mode,
        )
        self.position_display.set_position(state.position, self._heading)
        self.battery.set_charge(battery)
        self.attitude.setText(
            f"SIM ROLL {roll:+05.1f}°  PITCH {pitch:+05.1f}°  YAW {yaw % 360:05.1f}°"
        )
        seconds = int(self._elapsed)
        self.clock_label.setText(
            f"UPTIME  {seconds // 3600:02d}:{(seconds // 60) % 60:02d}:{seconds % 60:02d}"
        )
        self.mode_pill.setText("FLIGHT MODE / " + self._flight_mode)
        self._update_engineering_telemetry(state, observation, self._battery_state)
        self._sync_viewer(state)
        self.flightTelemetryUpdated.emit(self.current_telemetry())
