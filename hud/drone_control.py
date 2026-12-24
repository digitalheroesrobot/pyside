"""Drone flight HUD page; vehicle actions are deliberately simulated only."""

import math
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QSlider,
    QVBoxLayout,
    QWidget,
)
from hud.components import Drone3DView, HudButton, StatusPill, TelemetryCard


class DroneControlPage(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AEROS // UNMANNED FLIGHT SYSTEM")
        self.resize(1600, 960)
        self.setMinimumSize(1180, 760)
        self._tick = 0
        self._armed = False
        self._build_ui()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_demo)
        self.timer.start(1000)

    def _panel(self, title):
        frame = QFrame()
        frame.setObjectName("Panel")
        box = QVBoxLayout(frame)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(10)
        label = QLabel(title.upper())
        label.setObjectName("PanelTitle")
        box.addWidget(label)
        return frame, box

    def _build_ui(self):
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(18, 14, 18, 16)
        outer.setSpacing(12)
        self.setCentralWidget(root)
        header = QHBoxLayout()
        brand = QLabel("AEROS")
        brand.setStyleSheet(
            "font-size:22px;font-weight:800;letter-spacing:4px;color:#e7f3f7"
        )
        header.addWidget(brand)
        tag = QLabel("/  UNMANNED FLIGHT SYSTEM")
        tag.setObjectName("Eyebrow")
        header.addWidget(tag)
        header.addStretch()
        self.link = StatusPill("LINK ONLINE", "online")
        self.gps = StatusPill("GPS 3D FIX", "online")
        self.mode = StatusPill("STABILIZE", "neutral")
        for w in (self.link, self.gps, self.mode):
            header.addWidget(w)
        outer.addLayout(header)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#233744;border:0")
        outer.addWidget(line)
        workspace = QHBoxLayout()
        workspace.setSpacing(12)
        outer.addLayout(workspace, 1)

        left = QVBoxLayout()
        left.setSpacing(10)
        workspace.addLayout(left)
        heading = QLabel("FLIGHT TELEMETRY")
        heading.setObjectName("Eyebrow")
        left.addWidget(heading)
        self.alt = TelemetryCard("Altitude", "024.8", "m")
        self.speed = TelemetryCard("Ground speed", "08.4", "m/s")
        self.vspeed = TelemetryCard("Vertical speed", "+0.2", "m/s")
        self.yaw = TelemetryCard("Heading", "127", "deg")
        self.battery = TelemetryCard("Battery", "86", "%")
        self.battery.set_progress(86)
        for card in (self.alt, self.speed, self.vspeed, self.yaw, self.battery):
            card.setMinimumWidth(170)
            left.addWidget(card)
        left.addStretch()

        center = QVBoxLayout()
        center.setSpacing(10)
        workspace.addLayout(center, 1)
        viewhead = QHBoxLayout()
        label = QLabel("VEHICLE MODEL  /  LIVE ATTITUDE")
        label.setObjectName("Eyebrow")
        viewhead.addWidget(label)
        viewhead.addStretch()
        self.attitude = QLabel("ROLL +0.8°    PITCH -1.2°    YAW 127.0°")
        self.attitude.setStyleSheet("color:#64dcd1;font-size:10px;font-weight:700")
        viewhead.addWidget(self.attitude)
        center.addLayout(viewhead)
        self.drone = Drone3DView()
        center.addWidget(self.drone, 1)
        gpsrow = QHBoxLayout()
        self.lat = TelemetryCard("Latitude", "34.0522", "N")
        self.lon = TelemetryCard("Longitude", "118.2437", "W")
        self.linkq = TelemetryCard("Link quality", "98", "%")
        for card in (self.lat, self.lon, self.linkq):
            gpsrow.addWidget(card)
        center.addLayout(gpsrow)

        right = QVBoxLayout()
        right.setSpacing(10)
        workspace.addLayout(right)
        panel, box = self._panel("Flight controls")
        panel.setMinimumWidth(230)
        right.addWidget(panel)
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("FLIGHT MODE"))
        self.mode_btn = HudButton("STABILIZE  ▾")
        mode_row.addWidget(self.mode_btn)
        box.addLayout(mode_row)
        self.arm = HudButton("ARM MOTORS", "primary")
        self.arm.clicked.connect(self._toggle_arm)
        box.addWidget(self.arm)
        self.takeoff = HudButton("TAKEOFF  /  2.0 M")
        self.land = HudButton("LAND")
        self.rtl = HudButton("RETURN TO HOME")
        self.takeoff.clicked.connect(
            lambda: self._notice("Takeoff command preview — demo only")
        )
        self.land.clicked.connect(
            lambda: self._notice("Land command preview — demo only")
        )
        self.rtl.clicked.connect(
            lambda: self._notice("Return-to-home preview — demo only")
        )
        for button in (self.takeoff, self.land, self.rtl):
            box.addWidget(button)
        manual, mbox = self._panel("Manual input")
        self.throttle = QSlider(Qt.Orientation.Vertical)
        self.throttle.setRange(0, 100)
        self.throttle.setValue(42)
        self.throttle.setMinimumHeight(130)
        row = QHBoxLayout()
        row.addWidget(self.throttle, 0, Qt.AlignmentFlag.AlignHCenter)
        info = QVBoxLayout()
        info.addWidget(QLabel("THROTTLE"))
        self.throttle_value = QLabel("42%")
        self.throttle_value.setObjectName("MetricValue")
        info.addWidget(self.throttle_value)
        info.addStretch()
        row.addLayout(info)
        mbox.addLayout(row)
        self.throttle.valueChanged.connect(
            lambda v: self.throttle_value.setText(f"{v}%")
        )
        right.addWidget(manual, 1)
        health, hbox = self._panel("System health")
        for text in (
            "GPS satellites                 18",
            "IMU                         NOMINAL",
            "ESC                         NOMINAL",
        ):
            item = QLabel(text)
            item.setStyleSheet("color:#9bb0bd")
            hbox.addWidget(item)
        right.addWidget(health)
        footer = QHBoxLayout()
        self.notice = QLabel("SIMULATION DATA  •  NO VEHICLE CONNECTION")
        self.notice.setObjectName("Muted")
        footer.addWidget(self.notice)
        footer.addStretch()
        footer.addWidget(QLabel("HUD UI PROTOTYPE  /  BUILD 0.1"))
        outer.addLayout(footer)

    def _notice(self, text):
        self.notice.setText(text.upper())

    def _toggle_arm(self):
        self._armed = not self._armed
        self.arm.setText("DISARM MOTORS" if self._armed else "ARM MOTORS")
        self.arm.setObjectName("DangerButton" if self._armed else "PrimaryButton")
        self.arm.style().unpolish(self.arm)
        self.arm.style().polish(self.arm)
        self._notice(
            "ARMED — SIMULATED STATE ONLY"
            if self._armed
            else "DISARMED — SIMULATED STATE ONLY"
        )

    def _update_demo(self):
        self._tick += 1
        t = self._tick
        alt = 24.8 + 0.25 * math.sin(t / 5)
        speed = 8.4 + 0.35 * math.sin(t / 7)
        yaw = (127 + 0.2 * math.sin(t / 9)) % 360
        battery = max(0, 86 - t // 90)
        self.alt.set_value(f"{alt:05.1f}")
        self.speed.set_value(f"{speed:04.1f}")
        self.yaw.set_value(f"{yaw:03.0f}")
        self.battery.set_value(str(battery))
        self.battery.set_progress(battery)
        self.attitude.setText(
            f"ROLL {0.8 * math.sin(t / 4):+04.1f}°    PITCH {-1.2 * math.cos(t / 5):+04.1f}°    YAW {yaw:05.1f}°"
        )
