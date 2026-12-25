"""High-visibility primary flight display for the AEROS UAV flight deck."""

import math

from PySide6.QtCore import Qt, QRectF, QSize, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF, QImage
from PySide6.QtWidgets import QSizePolicy, QWidget


class PrimaryFlightDisplay(QWidget):
    """Attitude-centered PFD driven by the simulator's vehicle-state snapshot."""

    BG = "#07121b"
    PANEL = "#0b1b27"
    GRID = "#26323d"
    TEXT = "#e8f2f5"
    MUTED = "#7895a3"
    CYAN = "#67d8e8"
    YELLOW = "#ffd45a"
    RED = "#ff6b68"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._roll = 0.0
        self._pitch = 0.0
        self._heading = 0.0
        self._ground_speed = 0.0
        self._altitude = 0.0
        self._vertical_speed = 0.0
        self._armed = False
        self._flight_mode = "LANDED"
        self._camera_image = QImage()
        self.setMinimumSize(430, 430)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_flight_data(
        self,
        roll,
        pitch,
        heading,
        ground_speed,
        altitude,
        vertical_speed,
        armed=False,
        flight_mode="LANDED",
    ):
        """Accept one coherent vehicle-state snapshot; angles are degrees, SI units."""
        self._roll = float(roll)
        self._pitch = float(pitch)
        self._heading = float(heading) % 360.0
        self._ground_speed = max(0.0, float(ground_speed))
        self._altitude = float(altitude)
        self._vertical_speed = float(vertical_speed)
        self._armed = bool(armed)
        self._flight_mode = str(flight_mode).upper()
        self.update()

    def set_camera_frame(self, image):
        """Set the latest FPV frame rendered from the drone-mounted camera."""
        if isinstance(image, QImage):
            self._camera_image = image
            self.update()

    def sizeHint(self):
        return QSize(520, 470)

    @staticmethod
    def _font(p, size=9, bold=False):
        p.setFont(
            QFont(
                "DejaVu Sans Mono",
                size,
                QFont.Weight.Bold if bold else QFont.Weight.Medium,
            )
        )

    @classmethod
    def _text(cls, p, x, y, value, size=9, color=None, bold=False, align=None):
        cls._font(p, size, bold)
        p.setPen(QColor(color or cls.TEXT))
        if align is None:
            p.drawText(int(x), int(y), str(value))
        else:
            p.drawText(QRectF(x, y, 100, size + 8), align, str(value))

    @staticmethod
    def _rounded_panel(p, rect, fill, outline="#294653", radius=5):
        p.setPen(QPen(QColor(outline), 1))
        p.setBrush(QColor(fill))
        p.drawRoundedRect(rect, radius, radius)

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            self._paint_display(painter)
        finally:
            if painter.isActive():
                painter.end()

    def _paint_display(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#05090e"))

        # Flat, edge-to-edge instrument surface. Color is reserved for data and alerts.
        p.setPen(QPen(QColor("#27333e"), 1))
        p.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))

        # Minimal annunciator rail.
        self._text(p, 14, 22, "PRIMARY FLIGHT", 9, "#a9b7c2", True)
        p.setPen(QPen(QColor("#35434e"), 1))
        p.drawLine(14, 31, w - 14, 31)
        state_color = "#f0b85a" if self._armed else "#83919d"
        p.setBrush(QColor(state_color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(w - 151, 17), 3.2, 3.2)
        self._text(
            p,
            w - 141,
            21,
            ("ARMED" if self._armed else "STANDBY") + "  /  " + self._flight_mode,
            8,
            state_color,
            True,
        )

        # Instrument geometry.
        top = 43.0
        bottom = h - 65.0
        center_y = (top + bottom) * 0.5
        tape_w = max(68.0, min(82.0, w * 0.16))
        left_x = 10.0
        right_x = w - tape_w - 10.0
        gap = 15.0
        attitude_left = left_x + tape_w + gap
        attitude_right = right_x - gap
        attitude_w = max(120.0, attitude_right - attitude_left)
        cx = (attitude_left + attitude_right) * 0.5
        cy = center_y
        attitude_h = bottom - top - 4.0
        attitude_rect = QRectF(
            cx - attitude_w * 0.5, cy - attitude_h * 0.5, attitude_w, attitude_h
        )

        # The drone-mounted FPV camera is the background; the synthetic horizon
        # remains the fallback when no model camera frame is available.
        p.save()
        p.setClipRect(attitude_rect)
        if not self._camera_image.isNull():
            p.drawImage(attitude_rect, self._camera_image)
        p.translate(cx, cy)
        p.rotate(-self._roll)
        p.translate(0, self._pitch * attitude_h / 48.0)
        if self._camera_image.isNull():
            p.fillRect(QRectF(-w, -h, 2 * w, h), QColor("#17618a"))
            p.fillRect(QRectF(-w, 0, 2 * w, h), QColor("#73533d"))
        p.setPen(QPen(QColor("#e8edf0"), 1.4))
        p.drawLine(-w, 0, w, 0)
        for degrees in range(-40, 41, 5):
            if degrees == 0:
                continue
            y = -degrees * attitude_h / 48.0
            major = degrees % 10 == 0
            half = attitude_w * (0.23 if major else 0.13)
            p.setPen(QPen(QColor("#edf2f4"), 1.25 if major else 0.8))
            p.drawLine(QPointF(-half, y), QPointF(-7, y))
            p.drawLine(QPointF(7, y), QPointF(half, y))
            if major:
                self._text(p, -half - 19, y + 3, str(abs(degrees)), 7, "#edf2f4")
                self._text(p, half + 7, y + 3, str(abs(degrees)), 7, "#edf2f4")
        p.restore()
        p.setPen(QPen(QColor("#aebbc4"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(attitude_rect)

        # Bank scale and roll pointer.
        p.setPen(QPen(QColor("#e9eef1"), 1.2))
        for angle in (-60, -45, -30, -20, 0, 20, 30, 45, 60):
            p.save()
            p.translate(cx, attitude_rect.top() + 8)
            p.rotate(angle)
            length = 8 if angle in (-60, -30, 0, 30, 60) else 5
            p.drawLine(QPointF(0, 0), QPointF(0, length))
            p.restore()
        p.save()
        p.translate(cx, attitude_rect.top() + 8)
        p.rotate(self._roll)
        p.setPen(QPen(QColor("#f2c45d"), 1.6))
        p.setBrush(QColor("#f2c45d"))
        p.drawPolygon(QPolygonF([QPointF(0, 1), QPointF(-5, 9), QPointF(5, 9)]))
        p.restore()

        # Fixed aircraft reference symbol.
        p.setPen(
            QPen(QColor("#f2c45d"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        p.drawLine(QPointF(cx - 31, cy), QPointF(cx - 9, cy))
        p.drawLine(QPointF(cx + 9, cy), QPointF(cx + 31, cy))
        p.drawLine(QPointF(cx, cy - 6), QPointF(cx, cy + 7))
        p.setBrush(QColor("#f2c45d"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(
            QPolygonF(
                [QPointF(cx - 4, cy - 4), QPointF(cx + 4, cy - 4), QPointF(cx, cy + 3)]
            )
        )

        # Side tapes use real simulator ground speed and geometric altitude.
        tape_height = bottom - top - 4.0
        self._draw_tape(
            p,
            QRectF(left_x, top, tape_w, tape_height),
            "GS",
            self._ground_speed,
            "m/s",
            decimals=1,
            step=1.0,
        )
        self._draw_tape(
            p,
            QRectF(right_x, top, tape_w, tape_height),
            "ALT",
            self._altitude,
            "m",
            decimals=2,
            step=0.5,
        )

        # Vertical-speed pointer is kept in the gap beside the altitude tape.
        vsi_x = right_x - 7.0
        vsi_top = top + 24.0
        vsi_bottom = bottom - 8.0
        vsi_mid = (vsi_top + vsi_bottom) * 0.5
        vsi_height = vsi_bottom - vsi_top
        p.setPen(QPen(QColor("#667580"), 1))
        p.drawLine(QPointF(vsi_x, vsi_top), QPointF(vsi_x, vsi_bottom))
        for value in (-2, -1, 0, 1, 2):
            y = vsi_mid - value * vsi_height / 5.0
            p.drawLine(QPointF(vsi_x - 3, y), QPointF(vsi_x + 1, y))
        vsi_value = max(-2.0, min(2.0, self._vertical_speed))
        vsi_tip = vsi_mid - vsi_value * vsi_height / 5.0
        p.setPen(QPen(QColor(self.CYAN), 2))
        p.drawLine(QPointF(vsi_x, vsi_mid), QPointF(vsi_x, vsi_tip))
        p.setBrush(QColor(self.CYAN))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(vsi_x, vsi_tip), 2.5, 2.5)

        # Heading tape: conventional fixed lubber line, moving compass scale.
        heading_rect = QRectF(10, h - 54, w - 20, 42)
        p.setPen(QPen(QColor("#34414b"), 1))
        p.setBrush(QColor("#080e14"))
        p.drawRect(heading_rect)
        heading_center = w * 0.5
        p.setPen(QPen(QColor("#687783"), 1))
        p.drawLine(
            QPointF(heading_rect.left() + 8, heading_rect.top() + 25),
            QPointF(heading_rect.right() - 8, heading_rect.top() + 25),
        )
        pixels_per_degree = min(2.0, (w - 60.0) / 90.0)
        for delta in range(-45, 46, 5):
            x = heading_center + delta * pixels_per_degree
            if x < heading_rect.left() + 5 or x > heading_rect.right() - 5:
                continue
            major = delta % 15 == 0
            p.drawLine(
                QPointF(x, heading_rect.top() + 25),
                QPointF(x, heading_rect.top() + (7 if major else 16)),
            )
            if major:
                value = int(round((self._heading + delta) / 5.0) * 5) % 360
                label = {0: "N", 90: "E", 180: "S", 270: "W"}.get(value, f"{value:03d}")
                self._text(
                    p, x - 10, heading_rect.top() + 17, label, 7, "#d5dfe5", True
                )
        p.setPen(QPen(QColor(self.CYAN), 1.8))
        p.drawLine(
            QPointF(heading_center, heading_rect.top() + 2),
            QPointF(heading_center, heading_rect.bottom() - 2),
        )
        p.setBrush(QColor("#0c2731"))
        p.drawRect(QRectF(heading_center - 27, heading_rect.top() + 1, 54, 18))
        self._text(
            p,
            heading_center - 20,
            heading_rect.top() + 14,
            f"{self._heading:03.0f}°",
            9,
            self.CYAN,
            True,
        )

        # Small numeric references remain subordinate to the flight instruments.
        self._text(
            p,
            13,
            h - 3,
            f"ROLL {self._roll:+.1f}°   PITCH {self._pitch:+.1f}°",
            7,
            "#8b9aa5",
        )
        self._text(
            p, w - 112, h - 3, f"V/S {self._vertical_speed:+.2f} m/s", 7, "#8b9aa5"
        )

    def _draw_tape(self, p, rect, title, value, unit, decimals=1, step=1.0):
        # Flat scale with a centered digital readout; ticks scroll continuously.
        p.setPen(QPen(QColor("#34414b"), 1))
        p.setBrush(QColor("#080e14"))
        p.drawRect(rect)
        self._text(p, rect.left() + 7, rect.top() + 15, title, 8, "#dce5ea", True)
        self._text(p, rect.left() + 7, rect.top() + 27, unit, 7, "#7f909c", True)

        center_y = rect.center().y()
        spacing = 23.0
        base = math.floor(value / step) * step
        fraction = (value - base) / step
        for index in range(-5, 6):
            tick_value = base + index * step
            y = center_y + (index - fraction) * spacing
            if y < rect.top() + 32 or y > rect.bottom() - 13:
                continue
            p.setPen(QPen(QColor("#83919b"), 1))
            p.drawLine(QPointF(rect.right() - 8, y), QPointF(rect.right() - 3, y))
            label = f"{tick_value:.0f}" if step >= 1.0 else f"{tick_value:.1f}"
            self._text(p, rect.left() + 6, y - 4, label, 7, "#bdc8ce")

        readout = QRectF(rect.left() + 1, center_y - 16, rect.width() - 2, 32)
        p.setPen(QPen(QColor(self.CYAN), 1.2))
        p.setBrush(QColor("#10232b"))
        p.drawRect(readout)
        self._text(
            p,
            readout.left() + 5,
            readout.top() + 21,
            f"{value:.{decimals}f}",
            10,
            self.CYAN,
            True,
        )
