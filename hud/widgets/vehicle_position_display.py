"""Full-extent world map with a pulsing live vehicle marker."""

import math

from PySide6.QtCore import Qt, QPointF, QRectF, QSize, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget


class VehiclePositionDisplay(QWidget):
    """HUD-style top-down map in the simulator world frame (+X forward, +Y right)."""

    TEXT = "#e8f2f5"
    MUTED = "#7895a3"
    CYAN = "#55eaff"
    RED = "#ff354f"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._x = 0.0
        self._y = 0.0
        self._z = 0.0
        self._heading = 0.0
        self._pulse = True
        self.setMinimumHeight(210)
        self.setMinimumWidth(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._toggle_pulse)
        self._blink_timer.start(420)

    def sizeHint(self):
        return QSize(500, 230)

    def _toggle_pulse(self):
        self._pulse = not self._pulse
        self.update()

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

    def _text(self, painter, x, y, value, size=9, color=None, bold=False):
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
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#030d16"))

        self._text(p, 12, 17, "WORLD MAP  /  LIVE VEHICLE TRACK", 8, self.CYAN, True)
        self._text(p, w - 105, 17, f"HDG {self._heading:03.0f}°", 8, self.CYAN, True)

        map_rect = QRectF(9, 25, w - 18, h - 35)
        p.setPen(QPen(QColor(52, 225, 255, 110), 1))
        p.setBrush(QColor("#071923"))
        p.drawRoundedRect(map_rect, 4, 4)

        # Fit the complete visible world extent while keeping the home origin fixed.
        pad = 24.0
        radius_x = max(5.0, abs(self._x) * 1.25 + 2.0)
        radius_y = max(5.0, abs(self._y) * 1.25 + 2.0)
        scale = min(
            (map_rect.width() * 0.5 - pad) / radius_y,
            (map_rect.height() * 0.5 - pad) / radius_x,
        )
        scale = max(0.1, scale)
        center = map_rect.center()
        extent_x = (map_rect.height() * 0.5 - pad) / scale
        extent_y = (map_rect.width() * 0.5 - pad) / scale

        p.save()
        p.setClipRect(map_rect.adjusted(1, 1, -1, -1))
        # Full map grid, with stronger world axes and subtle range rings.
        p.setPen(QPen(QColor("#173744"), 1))
        grid_step = 5.0
        for value in range(-int(extent_x // grid_step), int(extent_x // grid_step) + 1):
            x = center.x() + value * grid_step * scale
            p.drawLine(QPointF(x, map_rect.top()), QPointF(x, map_rect.bottom()))
        for value in range(-int(extent_y // grid_step), int(extent_y // grid_step) + 1):
            y = center.y() + value * grid_step * scale
            p.drawLine(QPointF(map_rect.left(), y), QPointF(map_rect.right(), y))

        p.setPen(QPen(QColor(77, 193, 211, 130), 1.2))
        p.drawLine(
            QPointF(center.x(), map_rect.top()), QPointF(center.x(), map_rect.bottom())
        )
        p.drawLine(
            QPointF(map_rect.left(), center.y()), QPointF(map_rect.right(), center.y())
        )
        self._text(p, center.x() + 5, map_rect.top() + 13, "+X", 7, "#8baab7", True)
        self._text(p, map_rect.right() - 22, center.y() - 6, "+Y", 7, "#8baab7", True)
        self._text(
            p, map_rect.left() + 7, map_rect.bottom() - 7, "HOME / 0,0", 7, "#8baab7"
        )

        # Coordinates: map +X upward and +Y rightward.
        vehicle = QPointF(center.x() + self._y * scale, center.y() - self._x * scale)
        yaw = math.radians(self._heading)
        direction = QPointF(math.sin(yaw), -math.cos(yaw))
        tip = vehicle + direction * 13.0
        left = vehicle + QPointF(
            -direction.y() * 5.5 - direction.x() * 7.0,
            direction.x() * 5.5 - direction.y() * 7.0,
        )
        right = vehicle + QPointF(
            direction.y() * 5.5 - direction.x() * 7.0,
            -direction.x() * 5.5 - direction.y() * 7.0,
        )

        # Pulsing red target halo and bright center point.
        halo_alpha = 48 if self._pulse else 125
        p.setPen(QPen(QColor(255, 45, 67, halo_alpha), 2.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(vehicle, 15 if self._pulse else 11, 15 if self._pulse else 11)
        p.setPen(QPen(QColor(255, 55, 75, 190), 1))
        p.drawEllipse(vehicle, 8, 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.RED))
        p.drawEllipse(vehicle, 4.2, 4.2)
        p.setPen(QPen(QColor(255, 190, 198), 1.1))
        p.setBrush(QColor(255, 48, 68))
        p.drawPolygon(QPolygonF([tip, left, right]))
        p.restore()

        # HUD corner brackets and live coordinates along the lower edge.
        p.setPen(QPen(QColor(self.CYAN), 1.5))
        for x, y, sx, sy in (
            (map_rect.left(), map_rect.top(), 1, 1),
            (map_rect.right(), map_rect.top(), -1, 1),
            (map_rect.left(), map_rect.bottom(), 1, -1),
            (map_rect.right(), map_rect.bottom(), -1, -1),
        ):
            p.drawLine(QPointF(x, y), QPointF(x + sx * 12, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + sy * 12))

        self._text(
            p,
            15,
            h - 3,
            f"X {self._x:+.2f} m   Y {self._y:+.2f} m   Z {self._z:+.2f} m",
            8,
            self.TEXT,
            True,
        )
        self._text(p, w - 72, h - 3, "● TRACK", 7, self.RED, True)
