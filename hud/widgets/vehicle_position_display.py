"""Compact, map-linked vehicle position display for the flight deck."""

import math

from PySide6.QtCore import Qt, QPointF, QRectF, QSize
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget


class VehiclePositionDisplay(QWidget):
    """Top-down world-frame position graphic with colocated XYZ readouts."""

    TEXT = "#e8f2f5"
    MUTED = "#7895a3"
    CYAN = "#55dfd1"
    AMBER = "#f0c56b"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._x = 0.0
        self._y = 0.0
        self._z = 0.0
        self._heading = 0.0
        self.setMinimumHeight(176)
        self.setMinimumWidth(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        return QSize(500, 190)

    def set_position(self, position, heading_deg):
        if len(position) != 3:
            raise ValueError("position must contain world X, Y, and Z")
        values = tuple(float(value) for value in position)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("vehicle position values must be finite")
        self._x, self._y, self._z = values
        self._heading = float(heading_deg) % 360.0
        self.update()

    @staticmethod
    def _font(painter, size=9, bold=False):
        painter.setFont(
            QFont(
                "DejaVu Sans Mono",
                size,
                QFont.Weight.Bold if bold else QFont.Weight.Medium,
            )
        )

    def _draw_text(self, painter, x, y, value, size=9, color=None, bold=False):
        self._font(painter, size, bold)
        painter.setPen(QColor(color or self.TEXT))
        painter.drawText(QPointF(x, y), str(value))

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            self._paint(painter)
        finally:
            if painter.isActive():
                painter.end()

    def _paint(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        width, height = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#07111a"))

        self._draw_text(p, 10, 15, "TOP-DOWN POSITION", 8, self.MUTED, True)
        self._draw_text(
            p, width - 92, 15, f"HDG {self._heading:03.0f}°", 8, self.CYAN, True
        )

        plot_size = min(138.0, height - 34.0, width * 0.38)
        plot_size = max(112.0, plot_size)
        plot = QRectF(10, 23, plot_size, plot_size)
        center = plot.center()
        radius = plot.width() * 0.43
        extent = max(abs(self._x), abs(self._y), 2.0)
        world_range = max(5.0, math.ceil(extent / 5.0) * 5.0)
        pixels_per_meter = radius / world_range

        p.setPen(QPen(QColor("#263c49"), 1))
        p.setBrush(QColor("#091923"))
        p.drawEllipse(plot)

        # Fixed world-frame grid: +X points up, +Y points right.
        for fraction in (-1.0, -0.5, 0.0, 0.5, 1.0):
            offset = fraction * radius
            p.setPen(
                QPen(
                    QColor("#304651") if fraction == 0 else QColor("#1b303b"),
                    1 if fraction == 0 else 0.7,
                )
            )
            p.drawLine(
                QPointF(center.x() - radius, center.y() + offset),
                QPointF(center.x() + radius, center.y() + offset),
            )
            p.drawLine(
                QPointF(center.x() + offset, center.y() - radius),
                QPointF(center.x() + offset, center.y() + radius),
            )

        p.setPen(QPen(QColor("#708793"), 1.2))
        p.drawLine(center.x(), center.y() + 5, center.x(), center.y() - radius - 5)
        p.drawLine(center.x() - 5, center.y(), center.x() + radius + 5, center.y())
        self._draw_text(p, center.x() - 4, plot.top() + 9, "+X", 7, self.MUTED, True)
        self._draw_text(p, plot.right() - 18, center.y() - 7, "+Y", 7, self.MUTED, True)
        self._draw_text(p, plot.left() + 5, plot.bottom() - 4, "HOME", 6, self.MUTED)

        vehicle_x = center.x() + self._y * pixels_per_meter
        vehicle_y = center.y() - self._x * pixels_per_meter
        vehicle_point = QPointF(vehicle_x, vehicle_y)
        yaw = math.radians(self._heading)
        direction = QPointF(math.sin(yaw), -math.cos(yaw))
        tip = vehicle_point + direction * 13.0
        left_wing = vehicle_point + QPointF(
            -direction.y() * 5.5 - direction.x() * 7.0,
            direction.x() * 5.5 - direction.y() * 7.0,
        )
        right_wing = vehicle_point + QPointF(
            direction.y() * 5.5 - direction.x() * 7.0,
            -direction.x() * 5.5 - direction.y() * 7.0,
        )

        p.setPen(QPen(QColor(self.AMBER), 1.5))
        p.setBrush(QColor("#172a32"))
        p.drawEllipse(vehicle_point, 8, 8)
        p.setPen(QPen(QColor(self.CYAN), 1.8))
        p.setBrush(QColor(self.CYAN))
        p.drawPolygon(QPolygonF([tip, left_wing, right_wing]))
        p.setPen(QPen(QColor(self.AMBER), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(center, 3, 3)

        # Coordinate readouts sit beside the map for one-glance cross-checking.
        data_left = plot.right() + 16
        data_right = width - 10
        available = max(100.0, data_right - data_left)
        self._draw_text(p, data_left, 38, "WORLD POSITION", 8, self.MUTED, True)
        rows = (
            ("X", "FORWARD", self._x, self.CYAN),
            ("Y", "RIGHT", self._y, "#8fc8f0"),
            ("Z", "UP", self._z, self.AMBER),
        )
        row_top = 62.0
        row_gap = 34.0
        for index, (axis, label, value, color) in enumerate(rows):
            y = row_top + index * row_gap
            p.setPen(QPen(QColor("#263b47"), 1))
            p.drawLine(QPointF(data_left, y + 8), QPointF(data_right, y + 8))
            self._draw_text(p, data_left, y - 1, axis, 10, color, True)
            self._draw_text(p, data_left + 17, y - 1, label, 7, self.MUTED, True)
            value_text = f"{value:+.3f} m"
            self._font(p, 10, True)
            p.setPen(QColor(self.TEXT))
            p.drawText(
                QRectF(data_left + 17, y + 3, max(70.0, available - 17), 17),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                value_text,
            )

        self._draw_text(
            p, data_left, height - 5, f"MAP RANGE  ±{world_range:.0f} m", 7, self.MUTED
        )
