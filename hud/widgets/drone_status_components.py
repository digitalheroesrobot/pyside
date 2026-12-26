"""Reusable wireframe-drone HUD primitives."""

import math

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)


class DroneWireframeView(QWidget):
    """Perspective-projected, attitude-driven quadrotor wireframe display."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.telemetry = {}
        self.phase = 0.0
        self._prop_angles = [0.0, 0.0, 0.0, 0.0]
        self.setMinimumSize(420, 350)

    def set_telemetry(self, data):
        self.telemetry = dict(data or {})
        self.phase += 0.025
        motor_speeds = self.telemetry.get("motor_omega", (0, 0, 0, 0))
        for index, omega in enumerate(motor_speeds[:4]):
            self._prop_angles[index] += float(omega) / 30.0
        self.update()

    @staticmethod
    def _rotate(point, roll, pitch, yaw):
        x, y, z = point
        cr, sr = math.cos(roll), math.sin(roll)
        cp, sp = math.cos(pitch), math.sin(pitch)
        cy, sy = math.cos(yaw), math.sin(yaw)
        y, z = y * cr - z * sr, y * sr + z * cr
        x, z = x * cp + z * sp, -x * sp + z * cp
        return (x * cy - y * sy, x * sy + y * cy, z)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w * 0.5, h * 0.49
        radius = min(w * 0.39, h * 0.39)
        p.fillRect(self.rect(), QColor("#030b14"))

        # Restrained technical rings and radial reference marks.
        p.setBrush(Qt.BrushStyle.NoBrush)
        for r, alpha in ((radius * 0.94, 85), (radius * 0.78, 50), (radius * 0.58, 35)):
            p.setPen(QPen(QColor(42, 158, 194, alpha), 1, Qt.PenStyle.DashLine))
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(QPen(QColor(42, 132, 162, 55), 1))
        p.drawLine(QPointF(cx - radius, cy), QPointF(cx + radius, cy))
        p.drawLine(QPointF(cx, cy - radius), QPointF(cx, cy + radius))
        for deg in range(0, 360, 15):
            a = math.radians(deg)
            r1, r2 = radius * 0.90, radius * (0.96 if deg % 45 else 1.02)
            p.drawLine(
                QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                QPointF(cx + math.cos(a) * r2, cy + math.sin(a) * r2),
            )

        roll, pitch, yaw = self.telemetry.get("euler", (0, 0, 0))
        points = {
            "body_front": (0.62, 0, 0.02),
            "body_back": (-0.48, 0, -0.02),
            "body_left": (0, -0.32, 0),
            "body_right": (0, 0.32, 0),
            "motor_fl": (0.78, -1.35, 0.04),
            "motor_fr": (0.78, 1.35, 0.04),
            "motor_rl": (-0.78, -1.35, 0.04),
            "motor_rr": (-0.78, 1.35, 0.04),
            "camera": (0.82, 0, -0.32),
            "tail": (-1.05, 0, 0.02),
        }
        scale = radius * 0.48

        def project(name):
            x, y, z = self._rotate(points[name], roll, pitch, yaw)
            perspective = 1.0 / max(0.55, 1.0 + z * 0.10)
            return QPointF(
                cx + x * scale * perspective,
                cy - y * scale * perspective - z * scale * 0.75,
            )

        edges = [
            ("body_front", "body_left"),
            ("body_left", "body_back"),
            ("body_back", "body_right"),
            ("body_right", "body_front"),
            ("motor_fl", "body_front"),
            ("motor_fr", "body_front"),
            ("motor_rl", "body_back"),
            ("motor_rr", "body_back"),
            ("body_left", "body_right"),
            ("body_front", "camera"),
            ("body_back", "tail"),
        ]
        cyan = QColor("#56dfff")
        # Soft glow under-stroke followed by crisp technical linework.
        for a, b in edges:
            pa, pb = project(a), project(b)
            p.setPen(
                QPen(
                    QColor(33, 180, 255, 38),
                    7,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            p.drawLine(pa, pb)
            p.setPen(
                QPen(
                    QColor(72, 221, 255, 225),
                    1.7,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            p.drawLine(pa, pb)

        # Motor housings and propeller discs.
        motor_names = ("motor_fl", "motor_fr", "motor_rl", "motor_rr")
        for i, name in enumerate(motor_names):
            center = project(name)
            p.setPen(QPen(QColor("#8cecff"), 1.5))
            p.setBrush(QColor(7, 43, 62, 210))
            p.drawEllipse(center, 8, 8)
            p.setPen(QPen(QColor(75, 207, 255, 125), 1, Qt.PenStyle.DashLine))
            p.drawEllipse(center, 19, 19)
            angle = self._prop_angles[i]
            p.setPen(QPen(QColor(113, 230, 255, 170), 1.2))
            for blade in range(2):
                a = angle + blade * math.pi
                p.drawLine(
                    center,
                    QPointF(
                        center.x() + math.cos(a) * 17, center.y() + math.sin(a) * 17
                    ),
                )
        # Camera gimbal and front-facing lens.
        camera = project("camera")
        p.setPen(QPen(QColor("#b3f6ff"), 1.4))
        p.setBrush(QColor("#0b3042"))
        p.drawEllipse(camera, 7, 7)
        p.setBrush(QColor("#55eaff"))
        p.drawEllipse(camera, 2.5, 2.5)

        # Front direction marker and live attitude labels.
        p.setPen(QPen(QColor("#69f2db"), 1.4))
        p.drawLine(QPointF(cx, cy - radius * 0.98), QPointF(cx, cy - radius * 0.86))
        p.setFont(QFont("DejaVu Sans Mono", 8, QFont.Weight.Bold))
        p.setPen(QColor("#91cbd9"))
        p.drawText(
            QRectF(cx - 35, cy - radius - 19, 70, 14),
            Qt.AlignmentFlag.AlignCenter,
            "NOSE / +X",
        )
        p.setPen(QColor("#55eaff"))
        p.drawText(
            QRectF(12, h - 26, w - 24, 14),
            Qt.AlignmentFlag.AlignCenter,
            f"ROLL {math.degrees(roll):+05.1f}°   PITCH {math.degrees(pitch):+05.1f}°   YAW {math.degrees(yaw) % 360:05.1f}°",
        )
        p.end()


class HudDataPanel(QFrame):
    """Reusable compact panel for live drone-state values."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName("WireframeDataPanel")
        self.setStyleSheet("""
            QFrame#WireframeDataPanel {background:rgba(5,18,29,235);border:1px solid #17465a;border-radius:5px;}
            QLabel {background:transparent;}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 9)
        layout.setSpacing(5)
        head = QLabel(title.upper())
        head.setStyleSheet(
            "color:#70dff2;font-size:9px;font-weight:900;letter-spacing:1.3px;"
        )
        layout.addWidget(head)
        self.rows = {}
        self.bars = {}
        self.layout_box = layout

    def add_value(self, key, label, value="--", unit=""):
        row = QHBoxLayout()
        name = QLabel(label.upper())
        name.setStyleSheet("color:#6e94a7;font-size:8px;font-weight:800;")
        val = QLabel(str(value))
        val.setStyleSheet("color:#d9f7ff;font-size:10px;font-weight:900;")
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        unit_label = QLabel(unit)
        unit_label.setStyleSheet("color:#5e9bad;font-size:7px;font-weight:800;")
        row.addWidget(name)
        row.addStretch()
        row.addWidget(val)
        row.addWidget(unit_label)
        self.layout_box.addLayout(row)
        self.rows[key] = (val, unit_label)

    def add_bar(self, key, label):
        name = QLabel(label.upper())
        name.setStyleSheet("color:#6e94a7;font-size:8px;font-weight:800;")
        self.layout_box.addWidget(name)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setFixedHeight(5)
        bar.setStyleSheet("""
            QProgressBar{background:#102b3a;border:0;border-radius:2px;}
            QProgressBar::chunk{background:#48dff2;border-radius:2px;}
        """)
        self.layout_box.addWidget(bar)
        self.bars[key] = bar

    def set_value(self, key, value, unit=None, color="#d9f7ff"):
        if key not in self.rows:
            return
        label, unit_label = self.rows[key]
        label.setText(str(value))
        label.setStyleSheet(f"color:{color};font-size:10px;font-weight:900;")
        if unit is not None:
            unit_label.setText(unit)

    def set_bar(self, key, value):
        if key in self.bars:
            self.bars[key].setValue(max(0, min(100, int(value))))


class HudTelemetryFooter(QFrame):
    """Reusable horizontal strip of concise telemetry fields."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame{background:#071722;border:1px solid #164052;border-radius:4px;}"
        )
        self._values = {}
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 6, 10, 6)
        self._layout.setSpacing(18)

    def add_field(self, key, label, value="--"):
        box = QVBoxLayout()
        title = QLabel(label.upper())
        title.setStyleSheet("color:#5f91a4;font-size:7px;font-weight:800;")
        val = QLabel(str(value))
        val.setStyleSheet("color:#c9f4fb;font-size:10px;font-weight:900;")
        box.addWidget(title)
        box.addWidget(val)
        self._layout.addLayout(box)
        self._values[key] = val

    def set_value(self, key, value):
        if key in self._values:
            self._values[key].setText(str(value))
