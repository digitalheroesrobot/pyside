"""Pilot and environment page. Embed PilotEnvironmentPage directly in any PySide6 application."""

import math
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QBrush
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget
from hud.components import StatusPill, TelemetryCard
from hud.widgets.panels import HudPanel


class RadarScope(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.angle = 0
        self.setMinimumSize(300, 280)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._step)
        self.timer.start(80)

    def _step(self):
        self.angle = (self.angle + 3) % 360
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#07131d"))
        side = min(self.width(), self.height()) - 30
        cx, cy = self.width() / 2, self.height() / 2
        radius = side / 2
        p.setPen(QPen(QColor("#1b5960"), 1))
        for k in (1, 2, 3, 4):
            p.drawEllipse(
                int(cx - radius * k / 4),
                int(cy - radius * k / 4),
                int(radius * k / 2),
                int(radius * k / 2),
            )
        p.drawLine(int(cx - radius), int(cy), int(cx + radius), int(cy))
        p.drawLine(int(cx), int(cy - radius), int(cx), int(cy + radius))
        p.setPen(QPen(QColor("#4be0d1"), 2))
        a = math.radians(self.angle)
        p.drawLine(
            int(cx),
            int(cy),
            int(cx + radius * math.cos(a)),
            int(cy - radius * math.sin(a)),
        )
        p.setPen(Qt.PenStyle.NoPen)
        for deg, dist in ((42, 0.54), (132, 0.72), (238, 0.38), (310, 0.82)):
            aa = math.radians(deg)
            p.setBrush(QBrush(QColor("#67e5d8")))
            x = cx + radius * dist * math.cos(aa)
            y = cy - radius * dist * math.sin(aa)
            p.drawEllipse(int(x) - 3, int(y) - 3, 6, 6)
        p.setPen(QPen(QColor("#a6c3cb"), 1))
        p.drawText(12, 18, "AIRSPACE RADAR  /  SIMULATED CONTACTS")
        p.end()


class AttitudeIndicator(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 180)
        self.roll = 8
        self.pitch = 0

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        p.fillRect(r, QColor("#08131d"))
        cx, cy = r.center().x(), r.center().y()
        p.save()
        p.translate(cx, cy)
        p.rotate(self.roll)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#17445b")))
        p.drawRect(-400, -180, 800, 180)
        p.setBrush(QBrush(QColor("#765b3d")))
        p.drawRect(-400, 0, 800, 180)
        p.setPen(QPen(QColor("#d5e5e7"), 2))
        p.drawLine(-400, 0, 400, 0)
        p.restore()
        p.setPen(QPen(QColor("#54e1d4"), 2))
        p.drawLine(cx - 45, cy, cx - 12, cy)
        p.drawLine(cx + 12, cy, cx + 45, cy)
        p.drawEllipse(cx - 4, cy - 4, 8, 8)
        p.setPen(QPen(QColor("#9bb4bf"), 1))
        p.drawText(12, 18, "ATTITUDE  /  ARTIFICIAL HORIZON")
        p.end()


class PilotEnvironmentPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _panel(self, title):
        panel = HudPanel(title, parent=self)
        return panel, panel.content_layout

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 14)
        outer.setSpacing(12)
        head = QHBoxLayout()
        title = QLabel("AEROS  /  PILOT & ENVIRONMENT")
        title.setStyleSheet(
            "font-size:20px;font-weight:800;letter-spacing:3px;color:#e7f3f7"
        )
        head.addWidget(title)
        head.addStretch()
        head.addWidget(StatusPill("AIRSPACE CLEAR", "online"))
        head.addWidget(StatusPill("WEATHER NOMINAL", "online"))
        outer.addLayout(head)
        row = QHBoxLayout()
        row.setSpacing(12)
        outer.addLayout(row, 1)
        left = QVBoxLayout()
        row.addLayout(left, 1)
        radar, rb = self._panel("Airspace radar")
        rb.addWidget(RadarScope(), 1)
        left.addWidget(radar, 1)
        attitude, ab = self._panel("Flight attitude")
        ab.addWidget(AttitudeIndicator())
        left.addWidget(attitude)
        center = QVBoxLayout()
        row.addLayout(center, 1)
        cards = QHBoxLayout()
        for c in (
            TelemetryCard("Temperature", "18.4", "°C"),
            TelemetryCard("Wind speed", "3.2", "m/s"),
            TelemetryCard("Wind direction", "NW", ""),
            TelemetryCard("Visibility", "10.0", "km"),
        ):
            cards.addWidget(c)
        center.addLayout(cards)
        panel, pb = self._panel("Environmental intelligence")
        for line in (
            "WIND GUST                     4.1 m/s",
            "PRESSURE                    1013 hPa",
            "HUMIDITY                       42 %",
            "CLOUD BASE                  1,200 m",
            "PRECIPITATION                 NONE",
            "UV INDEX                         3 / 10",
        ):
            pb.addWidget(QLabel(line))
        center.addWidget(panel, 1)
        right = QVBoxLayout()
        row.addLayout(right, 1)
        health, hb = self._panel("Vehicle systems")
        for name, state in (
            ("FLIGHT CONTROLLER", "NOMINAL"),
            ("GNSS RECEIVER", "3D FIX"),
            ("IMU / MAGNETOMETER", "NOMINAL"),
            ("PROPULSION", "NOMINAL"),
            ("TELEMETRY LINK", "STRONG"),
            ("GIMBAL CAMERA", "READY"),
        ):
            line = QHBoxLayout()
            line.addWidget(QLabel(name))
            line.addStretch()
            line.addWidget(StatusPill(state, "online"))
            hb.addLayout(line)
        right.addWidget(health, 1)
        warning, wb = self._panel("Operational alerts")
        wb.addWidget(StatusPill("NO ACTIVE WARNINGS", "online"))
        wb.addWidget(
            QLabel(
                "All values on this page are demonstration data. Connect validated vehicle and weather data adapters before operational use."
            )
        )
        right.addWidget(warning)
        footer = QLabel(
            "PILOT DISPLAY  /  SIMULATED SENSOR DATA  /  NOT FOR FLIGHT OPERATIONS"
        )
        footer.setObjectName("Muted")
        outer.addWidget(footer)
