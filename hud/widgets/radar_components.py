"""Reusable circular radar and telemetry widgets for AEROS HUD pages."""

import math
from collections import deque

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QBrush,
    QConicalGradient,
    QRadialGradient,
    QFont,
)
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
    """Military-style PPI radar scope with range rings, azimuth scale and tracked contacts."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(390, 390)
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
        self._range_nm = 8.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self._timer.start(50)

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
        self._angle = (self._angle + 1.15) % 360.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()) - 34
        if side <= 0:
            painter.end()
            return
        cx, cy = self.width() / 2, self.height() / 2
        radius = side / 2
        center = QPointF(cx, cy)
        scope = QRectF(cx - radius, cy - radius, side, side)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#02090d"))
        painter.drawEllipse(center, radius + 13, radius + 13)
        painter.setBrush(QColor("#04130f"))
        painter.drawEllipse(center, radius, radius)

        from PySide6.QtGui import QPainterPath, QPolygonF

        path = QPainterPath()
        path.addEllipse(scope)
        painter.save()
        painter.setClipPath(path)

        # Polar grid and range rings.
        for index, fraction in enumerate((0.25, 0.50, 0.75, 1.0), start=1):
            r = radius * fraction
            painter.setPen(QPen(QColor("#245a45"), 1.0 if index < 4 else 1.4))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(center, r, r)
            painter.setPen(QColor("#67977a"))
            painter.setFont(QFont("Monospace", 7, QFont.Weight.DemiBold))
            painter.drawText(
                QPointF(cx + 5, cy - r + 12), f"{self._range_nm * fraction:g}"
            )

        # Azimuth spokes and compass bearings.
        for bearing in range(0, 360, 30):
            angle = math.radians(bearing - 90)
            inner = radius * (0.04 if bearing % 90 else 0.0)
            outer = radius
            p1 = QPointF(cx + math.cos(angle) * inner, cy + math.sin(angle) * inner)
            p2 = QPointF(cx + math.cos(angle) * outer, cy + math.sin(angle) * outer)
            painter.setPen(
                QPen(
                    QColor("#285a48" if bearing % 90 else "#39785b"),
                    1.0,
                    Qt.PenStyle.DotLine if bearing % 90 else Qt.PenStyle.SolidLine,
                )
            )
            painter.drawLine(p1, p2)

        # Fine azimuth ticks around the perimeter.
        for bearing in range(0, 360, 5):
            angle = math.radians(bearing - 90)
            major = bearing % 30 == 0
            r1 = radius - (10 if major else 4)
            r2 = radius
            painter.setPen(
                QPen(QColor("#70a889" if major else "#37634e"), 1.4 if major else 0.7)
            )
            painter.drawLine(
                QPointF(cx + math.cos(angle) * r1, cy + math.sin(angle) * r1),
                QPointF(cx + math.cos(angle) * r2, cy + math.sin(angle) * r2),
            )

        # Phosphor sweep: broad fading sector, soft halo and a bright leading edge.
        painter.save()
        painter.translate(center)
        painter.rotate(self._angle)
        sweep_rect = QRectF(-radius, -radius, side, side)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(72, 255, 150, 17))
        painter.drawPie(sweep_rect, 0, 58 * 16)
        painter.setBrush(QColor(72, 255, 150, 29))
        painter.drawPie(sweep_rect, 0, 22 * 16)
        painter.setBrush(QColor(120, 255, 176, 44))
        painter.drawPie(sweep_rect, 0, 7 * 16)
        painter.setPen(QPen(QColor(95, 255, 164, 75), 8.0))
        painter.drawLine(QPointF(0, 0), QPointF(radius - 2, 0))
        painter.setPen(QPen(QColor(155, 255, 195, 210), 2.2))
        painter.drawLine(QPointF(0, 0), QPointF(radius - 2, 0))
        painter.setPen(QPen(QColor(225, 255, 232, 245), 1.0))
        painter.drawLine(QPointF(0, 0), QPointF(radius - 2, 0))
        painter.restore()

        # Target returns: luminous phosphor blooms, pulse rings and track vectors.
        pulse = 0.5 + 0.5 * math.sin(math.radians(self._angle * 2.0))
        for index, (x, y, intensity) in enumerate(self._contacts, start=1):
            px = cx + (x - 0.5) * radius * 1.78
            py = cy + (y - 0.5) * radius * 1.78
            dx, dy = px - cx, py - cy
            distance = math.hypot(dx, dy)
            if distance > radius * 0.94:
                continue
            point = QPointF(px, py)
            bloom_radius = 10 + intensity * 8
            bloom = QRadialGradient(point, bloom_radius)
            bloom.setColorAt(0.0, QColor(175, 255, 205, int(105 + intensity * 85)))
            bloom.setColorAt(0.22, QColor(90, 255, 155, int(75 + intensity * 70)))
            bloom.setColorAt(0.58, QColor(55, 230, 125, int(24 + intensity * 38)))
            bloom.setColorAt(1.0, QColor(40, 210, 110, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bloom)
            painter.drawEllipse(point, bloom_radius, bloom_radius)
            painter.setPen(QPen(QColor(145, 255, 185, int(85 + pulse * 85)), 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(point, 5 + pulse * 2.5, 5 + pulse * 2.5)
            painter.setPen(QPen(QColor("#e1ffe9"), 1.0))
            painter.setBrush(QColor("#a4ffc0"))
            painter.drawEllipse(point, 2.8, 2.8)
            if index in (1, 2, 4, 6):
                painter.setPen(QPen(QColor(125, 255, 175, 175), 1.2))
                painter.drawLine(point, QPointF(px + 12 + index, py - 8 - index))
            painter.setPen(QColor("#c8f8d5"))
            painter.setFont(QFont("Monospace", 8, QFont.Weight.Bold))
            painter.drawText(QPointF(px + 9, py - 8), f"T{index:02d}")

        # Ownship symbol at the center.
        ownship = QPolygonF(
            [
                QPointF(cx, cy - 10),
                QPointF(cx - 6, cy + 7),
                QPointF(cx, cy + 3),
                QPointF(cx + 6, cy + 7),
            ]
        )
        painter.setPen(QPen(QColor("#d8fff0"), 1.3))
        painter.setBrush(QColor("#64f5c0"))
        painter.drawPolygon(ownship)
        painter.setPen(QPen(QColor("#6df5bb"), 1, Qt.PenStyle.DashLine))
        painter.drawEllipse(center, 13, 13)
        painter.restore()

        # Outer bezel and cardinal labels.
        painter.setPen(QPen(QColor("#4d9b70"), 1.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, radius, radius)
        painter.setPen(QColor("#c0e9ce"))
        painter.setFont(QFont("Monospace", 9, QFont.Weight.Bold))
        for label, dx, dy in (
            ("N", 0, -radius - 13),
            ("E", radius + 13, 3),
            ("S", 0, radius + 17),
            ("W", -radius - 13, 3),
        ):
            painter.drawText(
                QRectF(cx + dx - 9, cy + dy - 7, 18, 14),
                Qt.AlignmentFlag.AlignCenter,
                label,
            )
        painter.setPen(QColor("#80b995"))
        painter.setFont(QFont("Monospace", 7, QFont.Weight.Bold))
        painter.drawText(
            QRectF(cx - 70, cy + radius + 25, 140, 12),
            Qt.AlignmentFlag.AlignCenter,
            "PPI  /  RELATIVE BEARING",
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
