"""Reusable circular radar and telemetry widgets for AEROS HUD pages."""

import math
from collections import deque

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QConicalGradient, QFont
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QHBoxLayout, QWidget


CYAN = QColor("#55eaff")
MINT = QColor("#62f5d0")
MUTED = QColor("#638091")
PANEL = QColor("#0a1721")


class HudSection(QFrame):
    """Reusable framed HUD section with title, status and content layout."""

    def __init__(self, title, subtitle="", parent=None):
        super().__init__(parent)
        self.setObjectName("RadarHudSection")
        self.setStyleSheet("""
            QFrame#RadarHudSection {
                background:rgba(8,20,30,238);
                border:1px solid #1b4051;
                border-radius:8px;
            }
        """)
        self.content_layout = QVBoxLayout(self)
        self.content_layout.setContentsMargins(13, 11, 13, 12)
        self.content_layout.setSpacing(8)
        header = QHBoxLayout()
        self.title_label = QLabel(title.upper())
        self.title_label.setStyleSheet(
            "color:#bcecf3;font-size:10px;font-weight:900;letter-spacing:1.4px;"
        )
        header.addWidget(self.title_label)
        header.addStretch()
        self.status_label = QLabel("ONLINE")
        self.status_label.setStyleSheet(
            "color:#62f5d0;font-size:8px;font-weight:900;letter-spacing:1px;"
        )
        header.addWidget(self.status_label)
        self.content_layout.addLayout(header)
        if subtitle:
            hint = QLabel(subtitle.upper())
            hint.setStyleSheet("color:#587486;font-size:8px;font-weight:700;")
            self.content_layout.addWidget(hint)
        self.body_layout = QVBoxLayout()
        self.body_layout.setSpacing(7)
        self.content_layout.addLayout(self.body_layout, 1)

    def set_status(self, text, color="#62f5d0"):
        self.status_label.setText(str(text).upper())
        self.status_label.setStyleSheet(
            f"color:{color};font-size:8px;font-weight:900;letter-spacing:1px;"
        )


class CircularRadar(QWidget):
    """Reusable animated radar scope with configurable contacts and sweep."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(250, 250)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self._angle = 0.0
        self._contacts = [
            (0.22, 0.68, 0.95),
            (0.70, 0.30, 0.78),
            (0.78, 0.72, 0.62),
            (0.43, 0.22, 0.55),
            (0.34, 0.82, 0.38),
            (0.61, 0.56, 0.88),
        ]
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self._timer.start(40)

    def set_contacts(self, contacts):
        """Set contacts as normalized (x, y, intensity) tuples in the 0..1 range."""
        self._contacts = [
            (
                max(0.0, min(1.0, float(x))),
                max(0.0, min(1.0, float(y))),
                max(0.0, min(1.0, float(power))),
            )
            for x, y, power in contacts
        ]
        self.update()

    def _advance(self):
        self._angle = (self._angle + 1.7) % 360.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()) - 22
        if side <= 0:
            return
        cx, cy = self.width() / 2, self.height() / 2
        radius = side / 2
        center = QPointF(cx, cy)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(5, 18, 27, 245))
        painter.drawEllipse(center, radius, radius)

        clip = QRectF(cx - radius, cy - radius, side, side)
        painter.save()
        from PySide6.QtGui import QPainterPath

        path = QPainterPath()
        path.addEllipse(clip)
        painter.setClipPath(path)

        for fraction in (0.25, 0.50, 0.75, 1.0):
            r = radius * fraction
            painter.setPen(QPen(QColor(37, 105, 119, 115), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(center, r, r)

        painter.setPen(QPen(QColor(41, 117, 132, 105), 1, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(cx - radius, cy), QPointF(cx + radius, cy))
        painter.drawLine(QPointF(cx, cy - radius), QPointF(cx, cy + radius))
        painter.drawLine(
            QPointF(cx - radius * 0.707, cy - radius * 0.707),
            QPointF(cx + radius * 0.707, cy + radius * 0.707),
        )
        painter.drawLine(
            QPointF(cx - radius * 0.707, cy + radius * 0.707),
            QPointF(cx + radius * 0.707, cy - radius * 0.707),
        )

        painter.save()
        painter.translate(center)
        painter.rotate(self._angle)
        gradient = QConicalGradient(QPointF(0, 0), 0)
        gradient.setColorAt(0.0, QColor(65, 255, 221, 0))
        gradient.setColorAt(0.72, QColor(65, 255, 221, 8))
        gradient.setColorAt(0.94, QColor(65, 255, 221, 32))
        gradient.setColorAt(1.0, QColor(105, 255, 231, 150))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawPie(QRectF(-radius, -radius, side, side), 0, 58 * 16)
        painter.setPen(QPen(QColor(98, 255, 224, 185), 1.4))
        painter.drawLine(QPointF(0, 0), QPointF(radius, 0))
        painter.restore()

        for x, y, intensity in self._contacts:
            px = cx + (x - 0.5) * radius * 1.72
            py = cy + (y - 0.5) * radius * 1.72
            glow = QColor(91, 255, 211, int(35 + intensity * 90))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(px, py), 7 + intensity * 4, 7 + intensity * 4)
            painter.setBrush(QColor(151, 255, 226, 220))
            painter.drawEllipse(QPointF(px, py), 2.1, 2.1)

        painter.restore()
        painter.setPen(QPen(QColor(64, 190, 197, 150), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, radius, radius)
        painter.setPen(QPen(QColor(85, 234, 255, 150), 1))
        painter.drawLine(cx - 8, cy, cx + 8, cy)
        painter.drawLine(cx, cy - 8, cx, cy + 8)
        painter.setPen(QColor("#78a6b4"))
        painter.setFont(QFont("Monospace", 7, QFont.Weight.Bold))
        painter.drawText(
            QRectF(cx - 16, cy - radius - 15, 32, 12), Qt.AlignmentFlag.AlignCenter, "N"
        )
        painter.end()


class CircularGauge(QWidget):
    """Reusable compact circular telemetry gauge."""

    def __init__(self, title, value=0.0, unit="", maximum=100.0, parent=None):
        super().__init__(parent)
        self.title = title.upper()
        self.unit = unit
        self.maximum = max(float(maximum), 0.001)
        self.value = float(value)
        self._target_value = self.value
        self._animation_timer = QTimer(self)
        self._animation_timer.setInterval(16)
        self._animation_timer.timeout.connect(self._advance_value)
        self.setMinimumSize(112, 112)
        self.setMaximumHeight(170)

    def set_value(self, value):
        self._target_value = max(0.0, min(self.maximum, float(value)))
        if not self._animation_timer.isActive():
            self._animation_timer.start()

    def _advance_value(self):
        delta = self._target_value - self.value
        if abs(delta) < 0.08:
            self.value = self._target_value
            self._animation_timer.stop()
        else:
            self.value += delta * 0.24
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()) - 14
        cx, cy = self.width() / 2, self.height() / 2 + 3
        radius = side * 0.39
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        painter.setPen(
            QPen(QColor("#183443"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        painter.drawArc(rect, 225 * 16, -270 * 16)
        ratio = self.value / self.maximum
        color = QColor("#ffbd65") if ratio > 0.88 else QColor("#55eaff")
        painter.setPen(QPen(color, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(rect, 225 * 16, int(-270 * ratio * 16))
        painter.setPen(QColor("#e5f7fa"))
        painter.setFont(
            QFont("Monospace", max(9, int(side * 0.105)), QFont.Weight.Bold)
        )
        painter.drawText(
            QRectF(cx - radius, cy - 13, radius * 2, 25),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.value:.0f}",
        )
        painter.setPen(QColor("#6f94a4"))
        painter.setFont(QFont("Monospace", 7, QFont.Weight.Bold))
        painter.drawText(
            QRectF(cx - radius, cy + 10, radius * 2, 15),
            Qt.AlignmentFlag.AlignCenter,
            self.unit,
        )
        painter.setPen(QColor("#9fc4ce"))
        painter.setFont(QFont("Monospace", 8, QFont.Weight.Bold))
        painter.drawText(
            QRectF(0, 2, self.width(), 13), Qt.AlignmentFlag.AlignCenter, self.title
        )
        painter.end()


class TelemetryStrip(QFrame):
    """Reusable one-line telemetry value with label and state color."""

    def __init__(self, label, value="--", unit="", parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame{background:#0c1c27;border:1px solid #193746;border-radius:5px;}"
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(9, 6, 9, 6)
        name = QLabel(label.upper())
        name.setStyleSheet("color:#7091a0;font-size:8px;font-weight:800;")
        row.addWidget(name)
        row.addStretch()
        self.value_label = QLabel(str(value))
        self.value_label.setStyleSheet("color:#d8f4f5;font-size:11px;font-weight:900;")
        row.addWidget(self.value_label)
        self.unit_label = QLabel(unit)
        self.unit_label.setStyleSheet("color:#6e9baa;font-size:8px;font-weight:700;")
        row.addWidget(self.unit_label)

    def set_value(self, value, unit=None, color="#d8f4f5"):
        self.value_label.setText(str(value))
        self.value_label.setStyleSheet(f"color:{color};font-size:11px;font-weight:900;")
        if unit is not None:
            self.unit_label.setText(unit)


class MiniTrend(QWidget):
    """Reusable compact sparkline for recent telemetry samples."""

    def __init__(self, title, color="#55eaff", parent=None):
        super().__init__(parent)
        self.title = title.upper()
        self.color = QColor(color)
        self.samples = deque(
            [0.45, 0.48, 0.46, 0.52, 0.50, 0.57, 0.54, 0.60, 0.58, 0.63], maxlen=48
        )
        self.setMinimumHeight(68)

    def add_sample(self, value):
        self.samples.append(max(0.0, min(1.0, float(value))))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor("#7293a1"))
        painter.setFont(QFont("Monospace", 8, QFont.Weight.Bold))
        painter.drawText(2, 10, self.title)
        area = QRectF(2, 17, self.width() - 4, self.height() - 21)
        painter.setPen(QPen(QColor("#1b3b49"), 1, Qt.PenStyle.DashLine))
        for fraction in (0.25, 0.5, 0.75):
            y = area.top() + area.height() * fraction
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
        values = list(self.samples)
        if len(values) > 1:
            points = [
                QPointF(
                    area.left() + i * area.width() / (len(values) - 1),
                    area.bottom() - value * area.height(),
                )
                for i, value in enumerate(values)
            ]
            painter.setPen(
                QPen(self.color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            )
            for a, b in zip(points, points[1:]):
                painter.drawLine(a, b)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.color)
            painter.drawEllipse(points[-1], 2.7, 2.7)
        painter.end()
