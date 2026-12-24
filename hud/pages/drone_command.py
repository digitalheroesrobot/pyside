"""Drone command page. Embed DroneCommandPage directly in any PySide6 application."""
import math
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget
from hud.components import Drone3DView, HudButton, StatusPill, TelemetryCard


class DroneCommandPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tick = 0
        self._armed = False
        self._build_ui()
        self.timer = QTimer(self); self.timer.timeout.connect(self._update_demo); self.timer.start(1000)

    def _panel(self, title):
        frame = QFrame(); frame.setObjectName("Panel")
        box = QVBoxLayout(frame); box.setContentsMargins(14, 12, 14, 12); box.setSpacing(10)
        label = QLabel(title.upper()); label.setObjectName("PanelTitle"); box.addWidget(label)
        return frame, box

    def _build_ui(self):
        outer = QVBoxLayout(self); outer.setContentsMargins(18, 14, 18, 14); outer.setSpacing(12)
        header = QHBoxLayout()
        title = QLabel("AEROS  /  DRONE COMMAND"); title.setStyleSheet("font-size:20px;font-weight:800;letter-spacing:3px;color:#e7f3f7")
        header.addWidget(title); header.addStretch()
        self.link = StatusPill("LINK ONLINE", "online"); self.gps = StatusPill("GPS 3D FIX", "online")
        header.addWidget(self.link); header.addWidget(self.gps); outer.addLayout(header)
        workspace = QHBoxLayout(); workspace.setSpacing(12); outer.addLayout(workspace, 1)
        left = QVBoxLayout(); workspace.addLayout(left)
        label = QLabel("FLIGHT TELEMETRY"); label.setObjectName("Eyebrow"); left.addWidget(label)
        self.alt = TelemetryCard("Altitude", "024.8", "m"); self.speed = TelemetryCard("Ground speed", "08.4", "m/s")
        self.vspeed = TelemetryCard("Vertical speed", "+0.2", "m/s"); self.heading = TelemetryCard("Heading", "127", "deg")
        self.battery = TelemetryCard("Battery", "86", "%"); self.battery.set_progress(86)
        for card in (self.alt, self.speed, self.vspeed, self.heading, self.battery):
            card.setMinimumWidth(170); left.addWidget(card)
        left.addStretch()
        center = QVBoxLayout(); workspace.addLayout(center, 1)
        top = QHBoxLayout(); tag = QLabel("VEHICLE 3D MODEL  /  LIVE ATTITUDE"); tag.setObjectName("Eyebrow"); top.addWidget(tag); top.addStretch()
        self.attitude = QLabel("ROLL +0.8°   PITCH -1.2°   YAW 127.0°"); self.attitude.setStyleSheet("color:#64dcd1;font-size:10px;font-weight:700"); top.addWidget(self.attitude); center.addLayout(top)
        center.addWidget(Drone3DView(), 1)
        coords = QHBoxLayout()
        for card in (TelemetryCard("Latitude", "34.0522", "N"), TelemetryCard("Longitude", "118.2437", "W"), TelemetryCard("Link quality", "98", "%")):
            coords.addWidget(card)
        center.addLayout(coords)
        right = QVBoxLayout(); workspace.addLayout(right)
        panel, box = self._panel("Flight controls"); panel.setMinimumWidth(230); right.addWidget(panel)
        self.arm = HudButton("ARM MOTORS", "primary"); self.arm.clicked.connect(self._toggle_arm); box.addWidget(self.arm)
        for caption in ("TAKEOFF  /  2.0 M", "LAND", "RETURN TO HOME"):
            button = HudButton(caption); button.clicked.connect(lambda checked=False, text=caption: self._set_notice(f"{text} — DEMO ONLY")); box.addWidget(button)
        manual, mb = self._panel("Manual input"); row = QHBoxLayout()
        self.throttle = QSlider(Qt.Orientation.Vertical); self.throttle.setRange(0, 100); self.throttle.setValue(42); self.throttle.setMinimumHeight(130)
        row.addWidget(self.throttle, 0, Qt.AlignmentFlag.AlignHCenter)
        self.throttle_value = QLabel("42%"); self.throttle_value.setObjectName("MetricValue")
        self.throttle.valueChanged.connect(lambda value: self.throttle_value.setText(f"{value}%"))
        row.addWidget(self.throttle_value); mb.addLayout(row); right.addWidget(manual, 1)
        health, hb = self._panel("System health")
        for text in ("GPS SATELLITES                 18", "IMU                         NOMINAL", "ESC                         NOMINAL"):
            hb.addWidget(QLabel(text))
        right.addWidget(health)
        self.notice = QLabel("SIMULATION DATA  •  NO VEHICLE CONNECTION"); self.notice.setObjectName("Muted"); outer.addWidget(self.notice)

    def _set_notice(self, text):
        self.notice.setText(text.upper())

    def _toggle_arm(self):
        self._armed = not self._armed
        self.arm.setText("DISARM MOTORS" if self._armed else "ARM MOTORS")
        self.arm.setObjectName("DangerButton" if self._armed else "PrimaryButton")
        self.arm.style().unpolish(self.arm); self.arm.style().polish(self.arm)
        self._set_notice("ARMED — SIMULATED STATE ONLY" if self._armed else "DISARMED — SIMULATED STATE ONLY")

    def _update_demo(self):
        self._tick += 1; t = self._tick
        altitude = 24.8 + .25 * math.sin(t / 5); speed = 8.4 + .35 * math.sin(t / 7)
        yaw = (127 + .2 * math.sin(t / 9)) % 360; battery = max(0, 86 - t // 90)
        self.alt.set_value(f"{altitude:05.1f}"); self.speed.set_value(f"{speed:04.1f}")
        self.heading.set_value(f"{yaw:03.0f}"); self.battery.set_value(str(battery)); self.battery.set_progress(battery)
        self.attitude.setText(f"ROLL {0.8*math.sin(t/4):+04.1f}°   PITCH {-1.2*math.cos(t/5):+04.1f}°   YAW {yaw:05.1f}°")
