"""Mission and navigation page. Embed MissionNavigationPage directly in any PySide6 application."""

import math
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QBrush
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget, QListWidget
from hud.components import HudButton, StatusPill, TelemetryCard
from hud.widgets.panels import HudPanel
from hud.simulation.mission_simulation import MissionFlightSimulation


class MissionMap(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(520, 420)
        self.phase = 0

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        p.fillRect(r, QColor("#07131e"))
        p.setPen(QPen(QColor("#173746"), 1))
        for x in range(0, r.width(), 32):
            p.drawLine(x, 0, x, r.height())
        for y in range(0, r.height(), 32):
            p.drawLine(0, y, r.width(), y)
        # Stylized terrain contours and a navigational route.
        p.setPen(QPen(QColor("#123c49"), 1.2))
        for k in range(7):
            path = []
            for x in range(0, r.width() + 8, 8):
                y = int(
                    r.height() * (0.18 + k * 0.105)
                    + 22 * math.sin(x / 75 + k * 0.8)
                    + 9 * math.cos(x / 33 + k)
                )
                path.append((x, y))
            for a, b in zip(path, path[1:]):
                p.drawLine(*a, *b)
        pts = [
            (r.width() * 0.12, r.height() * 0.78),
            (r.width() * 0.27, r.height() * 0.62),
            (r.width() * 0.43, r.height() * 0.68),
            (r.width() * 0.60, r.height() * 0.38),
            (r.width() * 0.78, r.height() * 0.30),
            (r.width() * 0.88, r.height() * 0.16),
        ]
        p.setPen(QPen(QColor("#43d9ce"), 2.5, Qt.PenStyle.DashLine))
        for a, b in zip(pts, pts[1:]):
            p.drawLine(int(a[0]), int(a[1]), int(b[0]), int(b[1]))
        p.setPen(Qt.PenStyle.NoPen)
        for i, (x, y) in enumerate(pts):
            p.setBrush(
                QBrush(QColor("#f2c76c" if i in (0, len(pts) - 1) else "#4ce0d3"))
            )
            p.drawEllipse(int(x) - 5, int(y) - 5, 10, 10)
        x, y = pts[3]
        p.setBrush(QBrush(QColor(70, 224, 211, 35)))
        p.drawEllipse(int(x) - 24, int(y) - 24, 48, 48)
        p.setPen(QPen(QColor("#eaf7f8"), 1))
        p.drawText(18, 24, "MISSION AREA  /  LIVE TRACK PREVIEW")
        p.end()


class MissionNavigationPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.mission_simulation = MissionFlightSimulation()
        self.mission_executor = self.mission_simulation.mission
        self._mission_phase = "IDLE"
        self._build_ui()
        self.mission_timer = QTimer(self)
        self.mission_timer.timeout.connect(self._mission_tick)
        self.mission_timer.start(50)

    def _start_mission(self):
        try:
            self.mission_simulation.start()
        except RuntimeError:
            return
        self.mission_executor = self.mission_simulation.mission
        self.list.clear()
        self.list.addItem("01   TAKEOFF / HOME")
        for index, point in enumerate(self.mission_executor.waypoints, 1):
            self.list.addItem(
                f"{index + 1:02d}   A* WAYPOINT  {point[0]:.1f}, {point[1]:.1f}, {point[2]:.1f} m"
            )
        self.list.addItem(f"{self.list.count() + 1:02d}   LAND / HOME")
        self.mission_pill.setText("MISSION / TAKEOFF")
        self.mission_detail.setText("Automatic takeoff to 2.0 m")

    def _pause_mission(self):
        try:
            self.mission_simulation.pause()
        except RuntimeError:
            return
        self.mission_pill.setText("MISSION / PAUSED")
        self.mission_detail.setText("Mission paused; position hold remains active")

    def _resume_mission(self):
        try:
            self.mission_simulation.resume()
        except RuntimeError:
            return
        self.mission_pill.setText("MISSION / ACTIVE")
        self.mission_detail.setText("Mission resumed by operator")

    def _return_home(self):
        self.mission_simulation.return_home()
        self.mission_pill.setText("MISSION / RETURN HOME")

    def _abort_mission(self):
        self.mission_simulation.abort()
        self.mission_pill.setText("MISSION / ABORT LANDING")

    def _mission_tick(self):
        status = self.mission_simulation.step(0.05)
        phase = status["phase"]
        self.mission_executor = self.mission_simulation.mission
        self.mission_pill.setText("MISSION / " + phase.replace("_", " "))
        self.mission_detail.setText(
            f"{status['message']}  |  ALT {status['position_enu_m'][2]:.2f} m"
            f"  |  BATTERY {status['battery_fraction'] * 100:.0f}%"
        )
        x, y, z = status["position_enu_m"]
        self.position_detail.setText(f"{x:.2f}, {y:.2f}, {z:.2f} m")
        self.list.setCurrentRow(
            min(status["waypoint_index"] + 1, self.list.count() - 1)
        )

    def _panel(self, title):
        panel = HudPanel(title, parent=self)
        return panel, panel.content_layout

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 14)
        outer.setSpacing(12)
        head = QHBoxLayout()
        title = QLabel("AEROS  /  MISSION & NAVIGATION")
        title.setStyleSheet(
            "font-size:20px;font-weight:800;letter-spacing:3px;color:#e7f3f7"
        )
        head.addWidget(title)
        head.addStretch()
        self.mission_pill = StatusPill("MISSION / IDLE", "offline")
        head.addWidget(self.mission_pill)
        head.addWidget(StatusPill("GPS 3D FIX", "online"))
        outer.addLayout(head)
        row = QHBoxLayout()
        row.setSpacing(12)
        outer.addLayout(row, 1)
        left = QVBoxLayout()
        row.addLayout(left, 1)
        map_panel, map_box = self._panel("Tactical navigation map")
        self.map = MissionMap()
        map_box.addWidget(self.map, 1)
        left.addWidget(map_panel, 1)
        metrics = QHBoxLayout()
        for c in (
            TelemetryCard("Route distance", "2.85", "km"),
            TelemetryCard("Home distance", "0.72", "km"),
            TelemetryCard("ETA", "00:18", "min"),
            TelemetryCard("Waypoints", "06", ""),
        ):
            metrics.addWidget(c)
        left.addLayout(metrics)
        right = QVBoxLayout()
        row.addLayout(right)
        mission, mb = self._panel("Mission plan")
        mission.setMinimumWidth(290)
        self.list = QListWidget()
        self.list.addItem("01   TAKEOFF / HOME")
        for index, point in enumerate(self.mission_executor.waypoints, 1):
            self.list.addItem(
                f"{index + 1:02d}   A* WAYPOINT  {point[0]:.1f}, {point[1]:.1f}, {point[2]:.1f} m"
            )
        self.list.addItem(f"{self.list.count() + 1:02d}   LAND / HOME")
        self.list.setCurrentRow(2)
        mb.addWidget(self.list, 1)
        actions = QHBoxLayout()
        self.start_button = HudButton("START MISSION", "primary")
        self.pause_button = HudButton("PAUSE")
        self.resume_button = HudButton("RESUME")
        self.start_button.clicked.connect(self._start_mission)
        self.pause_button.clicked.connect(self._pause_mission)
        self.resume_button.clicked.connect(self._resume_mission)
        actions.addWidget(self.start_button)
        actions.addWidget(self.pause_button)
        actions.addWidget(self.resume_button)
        mb.addLayout(actions)
        safety_actions = QHBoxLayout()
        self.rtl_button = HudButton("RETURN HOME")
        self.abort_button = HudButton("ABORT")
        self.rtl_button.clicked.connect(self._return_home)
        self.abort_button.clicked.connect(self._abort_mission)
        safety_actions.addWidget(self.rtl_button)
        safety_actions.addWidget(self.abort_button)
        mb.addLayout(safety_actions)
        right.addWidget(mission, 1)
        status, sb = self._panel("Mission status")
        self.mission_detail = QLabel("Mission idle — start to begin simulated flight")
        self.mission_detail.setWordWrap(True)
        self.mission_detail.setStyleSheet("color:#9db8c5;font-size:11px;")
        sb.addWidget(self.mission_detail)
        sb.addWidget(QLabel("POSITION / ENU"))
        self.position_detail = QLabel("0.00, 0.00, 0.00 m")
        sb.addWidget(self.position_detail)
        right.addWidget(status)
        alert = QLabel(
            "ROUTE DISPLAY IS A SIMULATED HUD LAYER — NO FLIGHT PLAN IS SENT"
        )
        alert.setObjectName("Muted")
        outer.addWidget(alert)
