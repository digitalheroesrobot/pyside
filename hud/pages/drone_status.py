"""Live drone status dashboard with the selected GLB rendered as a rotating HUD."""

import math

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from hud.widgets.drone_model_hud import DroneModelHudView
from hud.widgets.drone_status_components import (
    HudCommunicationIndicator,
    HudDataPanel,
    HudMotorArray,
    HudSignalGraph,
    HudTelemetryFooter,
    HudVoiceCommandPanel,
)


class DroneStatusPage(QWidget):
    """Displays the selected airframe geometry and current simulated vehicle state."""

    def __init__(self, drone_page, parent=None):
        super().__init__(parent)
        self.drone_page = drone_page
        self._build_ui()
        viewer = self.drone_page.viewer
        viewer.droneModelsReady.connect(self._sync_airframe_models)
        viewer.droneSelectionChanged.connect(self.airframe.set_selected_model)
        self._sync_airframe_models(viewer.drone_models)
        self.drone_page.flightTelemetryUpdated.connect(self.set_telemetry)
        self.set_telemetry(self.drone_page.current_telemetry())

    def _build_ui(self):
        self.setObjectName("DroneStatusPage")
        self.setStyleSheet("""
            QWidget#DroneStatusPage {background:#030a12;}
            QLabel {background:transparent;}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(15, 12, 15, 12)
        root.setSpacing(9)

        header = QHBoxLayout()
        brand = QLabel("AEROS  /  UAV SYSTEM DIAGNOSTICS")
        brand.setStyleSheet(
            "color:#d9f8ff;font-size:18px;font-weight:1000;letter-spacing:2.4px;"
        )
        header.addWidget(brand)
        header.addStretch()
        self.status = QLabel("●  TELEMETRY LINK / SIM")
        self.status.setStyleSheet(
            "color:#63f5d2;font-size:9px;font-weight:900;letter-spacing:1px;"
        )
        header.addWidget(self.status)
        root.addLayout(header)

        subtitle = QLabel(
            "SELECTED AIRFRAME GEOMETRY  /  LIVE FLIGHT STATE  /  SENSOR & PROPULSION TELEMETRY"
        )
        subtitle.setStyleSheet(
            "color:#578397;font-size:8px;font-weight:800;letter-spacing:1.1px;"
        )
        root.addWidget(subtitle)

        main = QGridLayout()
        main.setHorizontalSpacing(7)
        main.setVerticalSpacing(9)
        main.setColumnStretch(0, 2)
        main.setColumnStretch(1, 6)
        main.setColumnStretch(2, 2)
        root.addLayout(main, 1)

        left = HudDataPanel("01 / Flight dynamics")
        left.setMinimumWidth(0)
        self.left_panel = left
        for key, label, unit in (
            ("altitude", "Altitude", "M"),
            ("speed", "Ground speed", "M/S"),
            ("vertical", "Vertical speed", "M/S"),
            ("heading", "Heading", "DEG"),
            ("roll", "Roll", "DEG"),
            ("pitch", "Pitch", "DEG"),
        ):
            left.add_value(key, label, "--", unit)
        left.add_bar("throttle", "Throttle demand")
        link_title = QLabel("04 / Communication link")
        link_title.setStyleSheet(
            "color:#70dff2;font-size:8px;font-weight:900;letter-spacing:1px;padding-top:7px;"
        )
        left.layout_box.addWidget(link_title)
        self.communication = HudCommunicationIndicator()
        left.layout_box.addWidget(self.communication)
        main.addWidget(left, 0, 0)

        center = HudDataPanel("02 / Selected airframe geometry")
        center.setMinimumWidth(0)
        self.airframe = DroneModelHudView()
        center.layout_box.addWidget(self.airframe, 1)
        main.addWidget(center, 0, 1)

        right = HudDataPanel("03 / Propulsion & power")
        right.setMinimumWidth(0)
        self.right_panel = right
        for key, label, unit in (
            ("battery", "Battery", "%"),
            ("mode", "Flight mode", ""),
            ("armed", "Motor state", ""),
        ):
            right.add_value(key, label, "--", unit)
        right.add_bar("battery_bar", "Battery reserve")
        motor_title = QLabel("05 / PROPULSION SYSTEM")
        motor_title.setStyleSheet(
            "color:#70dff2;font-size:8px;font-weight:900;letter-spacing:1px;padding-top:7px;"
        )
        right.layout_box.addWidget(motor_title)
        self.motor_array = HudMotorArray()
        right.layout_box.addWidget(self.motor_array, 1)
        main.addWidget(right, 0, 2)

        signal_row = QHBoxLayout()
        signal_row.setSpacing(8)
        self.signal_graph = HudSignalGraph()
        self.voice_commands = HudVoiceCommandPanel()
        signal_row.addWidget(self.signal_graph, 7)
        signal_row.addWidget(self.voice_commands, 3)
        root.addLayout(signal_row)

        self.footer = HudTelemetryFooter()
        for key, label in (
            ("x", "WORLD X / M"),
            ("y", "WORLD Y / M"),
            ("z", "WORLD Z / M"),
            ("vx", "VELOCITY X"),
            ("vy", "VELOCITY Y"),
            ("vz", "VELOCITY Z"),
            ("motors", "MOTOR RPM AVG"),
        ):
            self.footer.add_field(key, label)
        root.addWidget(self.footer)

        note = QLabel(
            "AIRFRAME: ORIGINAL SELECTED GLB / GEOMETRY-ONLY HUD / SIMULATOR TELEMETRY"
        )
        note.setStyleSheet(
            "color:#466b7d;font-size:7px;font-weight:800;letter-spacing:.8px;"
        )
        root.addWidget(note)

    def _sync_airframe_models(self, models):
        viewer = self.drone_page.viewer
        self.airframe.set_models(models, viewer._selected_drone_index)

    def set_telemetry(self, data):
        """Update all HUD instruments from one simulator snapshot."""
        if not data:
            return
        pos = data.get("position", (0, 0, 0))
        vel = data.get("velocity", (0, 0, 0))
        euler = data.get("euler", (0, 0, 0))
        motors = data.get("motor_omega", (0, 0, 0, 0))
        rpm = [abs(float(v)) * 60.0 / (2.0 * math.pi) for v in motors]
        battery = float(data.get("battery_percent", 0.0))
        speed = math.hypot(float(vel[0]), float(vel[1]))
        values = {
            "altitude": (f"{float(pos[2]):.2f}", "M"),
            "speed": (f"{speed:.2f}", "M/S"),
            "vertical": (f"{float(vel[2]):+.2f}", "M/S"),
            "heading": (f"{math.degrees(float(euler[2])) % 360:03.0f}", "DEG"),
            "roll": (f"{math.degrees(float(euler[0])):+.1f}", "DEG"),
            "pitch": (f"{math.degrees(float(euler[1])):+.1f}", "DEG"),
            "motor1": (f"{rpm[0]:.0f}", "RPM"),
            "motor2": (f"{rpm[1]:.0f}", "RPM"),
            "motor3": (f"{rpm[2]:.0f}", "RPM"),
            "motor4": (f"{rpm[3]:.0f}", "RPM"),
            "battery": (f"{battery:.0f}", "%"),
            "mode": (str(data.get("flight_mode", "UNKNOWN")), ""),
            "armed": ("ARMED" if data.get("armed") else "SAFE", ""),
        }
        for key, (value, unit) in values.items():
            target = self.left_panel if key in self._left_keys else self.right_panel
            target.set_value(key, value, unit)
        self.left_panel.set_bar("throttle", float(data.get("throttle_percent", 0)))
        self.right_panel.set_bar("battery_bar", battery)
        self.communication.set_link_state(True)
        self.motor_array.set_motor_state(
            motors,
            bool(data.get("armed")),
            motor_thrust=data.get("motor_thrust", ()),
            electrical=data.get("electrical", {}),
            throttle_percent=data.get("throttle_percent", 0.0),
            max_rotor_speed=data.get("max_rotor_speed", 1.0),
        )
        self.signal_graph.add_sample(float(pos[2]), float(vel[2]), speed)
        for key, value in zip(("x", "y", "z"), pos):
            self.footer.set_value(key, f"{float(value):+.3f}")
        for key, value in zip(("vx", "vy", "vz"), vel):
            self.footer.set_value(key, f"{float(value):+.3f}")
        self.footer.set_value("motors", f"{sum(rpm) / max(1, len(rpm)):.0f}")
        armed = bool(data.get("armed"))
        self.status.setText(
            "●  MOTORS ARMED / LIVE SIM" if armed else "●  TELEMETRY LINK / SIM"
        )
        self.status.setStyleSheet(
            "color:#ffca75;font-size:9px;font-weight:900;letter-spacing:1px;"
            if armed
            else "color:#63f5d2;font-size:9px;font-weight:900;letter-spacing:1px;"
        )

    @property
    def _left_keys(self):
        return {"altitude", "speed", "vertical", "heading", "roll", "pitch"}
