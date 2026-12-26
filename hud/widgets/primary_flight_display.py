"""High-visibility primary flight display for the AEROS UAV flight deck."""

import math

from PySide6.QtCore import Qt, QRectF, QSize, QPointF
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
    QPolygonF,
    QImage,
    QLinearGradient,
    QPainterPath,
)
from PySide6.QtWidgets import QSizePolicy, QWidget


class PrimaryFlightDisplay(QWidget):
    """Attitude-centered PFD driven by the simulator's vehicle-state snapshot."""

    BG = "#030a12"
    PANEL = "#071724"
    GRID = "#183b4c"
    TEXT = "#e8fbff"
    MUTED = "#7197a8"
    CYAN = "#54f4ff"
    YELLOW = "#ffd66b"
    RED = "#ff547d"
    GREEN = "#72ffcf"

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
        """Render a camera-first electro-optical HUD with restrained tactical symbology."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w, h = self.width(), self.height()
        frame = QRectF(0, 0, w, h)

        if not self._camera_image.isNull():
            p.drawImage(frame, self._camera_image)
        else:
            p.fillRect(frame, QColor("#071018"))
            p.setPen(QPen(QColor(80, 190, 205, 24), 1))
            for x in range(0, w, 40):
                p.drawLine(x, 0, x, h)
            for y in range(0, h, 40):
                p.drawLine(0, y, w, y)
            p.setPen(QColor("#9bb8c1"))
            self._text(
                p,
                w * 0.5 - 80,
                h * 0.5,
                "EO / FPV SIGNAL ACQUIRING",
                8,
                "#b9d6dc",
                True,
            )

        # Edge-weighted glass shading keeps the center image clear.
        shade = QLinearGradient(0, 0, 0, h)
        shade.setColorAt(0.0, QColor(1, 8, 13, 190))
        shade.setColorAt(0.16, QColor(1, 8, 13, 28))
        shade.setColorAt(0.72, QColor(1, 8, 13, 8))
        shade.setColorAt(1.0, QColor(1, 8, 13, 205))
        p.fillRect(frame, shade)

        white = QColor("#e8f6f2")
        cyan = QColor("#73efff")
        lime = QColor("#c8ff79")
        amber = QColor("#ffd477")
        muted = QColor(190, 220, 220, 170)

        # Optical frame and clipped corner marks.
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(220, 246, 240, 105), 1))
        p.drawRect(QRectF(5.5, 5.5, w - 11, h - 11))
        corner = max(20, min(34, int(min(w, h) * 0.085)))
        p.setPen(QPen(cyan, 1.6))
        for x, y, sx, sy in (
            (9, 9, 1, 1),
            (w - 9, 9, -1, 1),
            (9, h - 9, 1, -1),
            (w - 9, h - 9, -1, -1),
        ):
            p.drawLine(QPointF(x, y), QPointF(x + sx * corner, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + sy * corner))

        # Header: compact mission identity and system state.
        header = QRectF(13, 13, w - 26, 34)
        p.fillRect(header, QColor(2, 11, 17, 190))
        p.setPen(QPen(QColor(100, 225, 230, 130), 1))
        p.drawLine(QPointF(13, 47), QPointF(w - 13, 47))
        self._text(p, 21, 28, "AEROS", 9, cyan, True)
        self._text(p, 21, 40, "ELECTRO-OPTICAL / 01", 6, muted, True)
        p.setPen(QPen(QColor(100, 225, 230, 100), 1))
        p.drawLine(QPointF(112, 19), QPointF(112, 41))
        state_color = lime if self._armed else amber
        self._text(
            p,
            124,
            28,
            "●  RECORDING" if self._armed else "○  STANDBY",
            8,
            state_color,
            True,
        )
        self._text(
            p, 124, 40, "FLIGHT MODE  /  " + self._flight_mode[:16], 6, muted, True
        )
        self._text(p, w - 100, 29, "UAV-01  •  SIM", 7, white, True)

        # Left and right instrument rails with prominent digital values.
        def rail(x, y, label, value, unit, side="left", accent=lime):
            width = 82
            p.fillRect(QRectF(x, y - 13, width, 43), QColor(1, 10, 15, 174))
            p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 185), 1))
            if side == "left":
                p.drawLine(QPointF(x, y - 13), QPointF(x, y + 30))
                p.drawLine(QPointF(x, y - 13), QPointF(x + 13, y - 13))
                tx = x + 8
            else:
                p.drawLine(QPointF(x + width, y - 13), QPointF(x + width, y + 30))
                p.drawLine(QPointF(x + width - 13, y - 13), QPointF(x + width, y - 13))
                tx = x + 5
            self._text(p, tx, y, label, 6, muted, True)
            self._text(p, tx, y + 17, value, 12, accent, True)
            self._text(p, tx + 48, y + 17, unit, 6, white, True)

        left_x, right_x = 17, max(17, w - 99)
        rail(left_x, 72, "BARO ALT", f"{self._altitude:+.1f}", "M", accent=lime)
        rail(left_x, 126, "GND SPEED", f"{self._ground_speed:.1f}", "M/S", accent=cyan)
        rail(
            left_x,
            180,
            "CLIMB RATE",
            f"{self._vertical_speed:+.2f}",
            "M/S",
            accent=lime,
        )
        rail(right_x, 72, "HEADING", f"{self._heading:03.0f}", "DEG", "right", cyan)
        rail(right_x, 126, "ROLL", f"{self._roll:+.1f}", "DEG", "right", white)
        rail(right_x, 180, "PITCH", f"{self._pitch:+.1f}", "DEG", "right", white)

        # Fine graduated side scales, deliberately static relative to the camera.
        scale_top, scale_bottom = 238, h - 88
        p.setPen(QPen(QColor(190, 230, 225, 105), 1))
        for side_x, direction in ((12, 1), (w - 12, -1)):
            p.drawLine(QPointF(side_x, scale_top), QPointF(side_x, scale_bottom))
            for n in range(11):
                yy = scale_top + n * (scale_bottom - scale_top) / 10
                length = 8 if n % 5 == 0 else 4
                p.drawLine(
                    QPointF(side_x, yy), QPointF(side_x + direction * length, yy)
                )

        # Attitude indicator: a clipped moving horizon and pitch ladder,
        # with a fixed bank scale and roll pointer.
        attitude_cx, attitude_cy = w * 0.5, h * 0.49
        attitude_radius = max(54, min(68, int(min(w, h) * 0.16)))
        attitude_clip = QPainterPath()
        attitude_clip.addEllipse(
            QPointF(attitude_cx, attitude_cy),
            attitude_radius,
            attitude_radius,
        )
        p.save()
        p.setClipPath(attitude_clip)
        p.translate(attitude_cx, attitude_cy)
        p.rotate(-self._roll)
        pitch_offset = max(
            -attitude_radius * 1.8, min(attitude_radius * 1.8, self._pitch * 1.55)
        )
        p.setPen(QPen(QColor(255, 220, 125, 230), 1.5))
        p.drawLine(
            QPointF(-attitude_radius * 1.4, pitch_offset),
            QPointF(attitude_radius * 1.4, pitch_offset),
        )
        p.setPen(QPen(QColor(230, 245, 240, 210), 1.1))
        for pitch_mark in range(-30, 31, 10):
            if pitch_mark == 0:
                continue
            yy = pitch_offset - pitch_mark * 1.55
            half_width = 17 if abs(pitch_mark) % 20 == 0 else 11
            p.drawLine(QPointF(-half_width, yy), QPointF(half_width, yy))
            p.drawLine(QPointF(-half_width, yy), QPointF(-half_width + 4, yy - 3))
            p.drawLine(QPointF(half_width - 4, yy - 3), QPointF(half_width, yy))
            # Numeric pitch graduations are attached to each ladder line.
            p.setPen(QColor(255, 238, 190, 235))
            p.setFont(QFont("DejaVu Sans Mono", 6, QFont.Weight.Bold))
            label = f"{pitch_mark:+d}°"
            p.drawText(
                QRectF(-attitude_radius + 2, yy - 8, 31, 15),
                Qt.AlignmentFlag.AlignCenter,
                label,
            )
            p.drawText(
                QRectF(attitude_radius - 33, yy - 8, 31, 15),
                Qt.AlignmentFlag.AlignCenter,
                label,
            )
        p.restore()

        # Fixed bank-angle scale; the top pointer rotates with aircraft roll.
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(225, 245, 240, 195), 1.2))
        p.drawArc(
            QRectF(
                attitude_cx - attitude_radius,
                attitude_cy - attitude_radius,
                attitude_radius * 2,
                attitude_radius * 2,
            ),
            35 * 16,
            110 * 16,
        )
        for bank_mark in (-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60):
            angle = math.radians(bank_mark - 90)
            inner = attitude_radius - (10 if bank_mark % 30 == 0 else 6)
            outer = attitude_radius
            p.drawLine(
                QPointF(
                    attitude_cx + math.cos(angle) * inner,
                    attitude_cy + math.sin(angle) * inner,
                ),
                QPointF(
                    attitude_cx + math.cos(angle) * outer,
                    attitude_cy + math.sin(angle) * outer,
                ),
            )
        # Numeric bank-angle graduations make the fixed scale readable at a glance.
        p.setPen(QColor(220, 246, 242, 235))
        p.setFont(QFont("DejaVu Sans Mono", 6, QFont.Weight.Bold))
        for bank_value in (-60, -45, -30, 30, 45, 60):
            bank_rad = math.radians(bank_value - 90)
            label_radius = attitude_radius + 9
            label_x = attitude_cx + math.cos(bank_rad) * label_radius
            label_y = attitude_cy + math.sin(bank_rad) * label_radius
            p.drawText(
                QRectF(label_x - 12, label_y - 7, 24, 14),
                Qt.AlignmentFlag.AlignCenter,
                str(abs(bank_value)),
            )
        # The live roll angle is shown numerically beside the roll pointer.
        roll_angle = math.radians(self._roll - 90)
        pointer_tip = QPointF(
            attitude_cx + math.cos(roll_angle) * (attitude_radius - 2),
            attitude_cy + math.sin(roll_angle) * (attitude_radius - 2),
        )
        pointer_left = QPointF(
            attitude_cx + math.cos(roll_angle + 2.45) * 8,
            attitude_cy + math.sin(roll_angle + 2.45) * 8,
        )
        pointer_right = QPointF(
            attitude_cx + math.cos(roll_angle - 2.45) * 8,
            attitude_cy + math.sin(roll_angle - 2.45) * 8,
        )
        p.setPen(QPen(QColor("#c8ff79"), 1))
        p.setBrush(QColor("#c8ff79"))
        p.drawPolygon(QPolygonF([pointer_tip, pointer_left, pointer_right]))

        # Central electro-optical boresight: segmented brackets, not a generic crosshair.
        cx, cy = w * 0.5, h * 0.49
        p.setPen(QPen(QColor(235, 250, 242, 205), 1.15))
        outer = max(24, min(38, int(min(w, h) * 0.09)))
        gap = 9
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            p.drawLine(
                QPointF(cx + sx * gap, cy + sy * (outer + 7)),
                QPointF(cx + sx * outer, cy + sy * (outer + 7)),
            )
            p.drawLine(
                QPointF(cx + sx * (outer + 7), cy + sy * gap),
                QPointF(cx + sx * (outer + 7), cy + sy * outer),
            )
        p.setPen(QPen(QColor(cyan.red(), cyan.green(), cyan.blue(), 190), 1))
        p.drawEllipse(QPointF(cx, cy), 15, 15)
        p.drawEllipse(QPointF(cx, cy), 3, 3)
        p.drawLine(QPointF(cx - 27, cy), QPointF(cx - 19, cy))
        p.drawLine(QPointF(cx + 19, cy), QPointF(cx + 27, cy))
        p.drawLine(QPointF(cx, cy - 27), QPointF(cx, cy - 19))
        p.drawLine(QPointF(cx, cy + 19), QPointF(cx, cy + 27))
        p.setPen(QPen(QColor(255, 255, 255, 110), 1, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(cx, cy - 62), QPointF(cx, cy - 34))
        p.drawLine(QPointF(cx, cy + 34), QPointF(cx, cy + 62))

        # Bottom heading tape and digital heading window.
        tape_y = h - 54
        p.fillRect(QRectF(13, tape_y - 12, w - 26, 43), QColor(1, 9, 14, 205))
        p.setPen(QPen(QColor(110, 225, 225, 125), 1))
        p.drawLine(QPointF(20, tape_y), QPointF(w - 20, tape_y))
        center = w * 0.5
        px_per_degree = min(2.1, (w - 60) / 80)
        for delta in range(-40, 41, 5):
            xx = center + delta * px_per_degree
            if not 20 <= xx <= w - 20:
                continue
            major = delta % 10 == 0
            p.drawLine(QPointF(xx, tape_y), QPointF(xx, tape_y - (9 if major else 4)))
            if delta % 20 == 0:
                bearing = int(round((self._heading + delta) / 5) * 5) % 360
                label = {0: "N", 90: "E", 180: "S", 270: "W"}.get(
                    bearing, f"{bearing:03d}"
                )
                self._text(p, xx - 9, tape_y - 13, label, 6, white, True)
        p.setPen(QPen(lime, 1.6))
        p.drawLine(QPointF(center, tape_y - 12), QPointF(center, tape_y + 4))
        p.fillRect(QRectF(center - 24, tape_y + 5, 48, 15), QColor(7, 27, 32, 235))
        self._text(
            p, center - 17, tape_y + 16, f"{self._heading:03.0f}°", 8, lime, True
        )

        # Footer carries attitude and sensor-source state, not duplicate telemetry cards.
        self._text(
            p,
            20,
            h - 17,
            f"ATT  R {self._roll:+.1f}°  /  P {self._pitch:+.1f}°",
            6,
            white,
            True,
        )
        self._text(p, w - 112, h - 17, "EO SENSOR  /  LIVE", 6, cyan, True)

    def _draw_tape(self, p, rect, title, value, unit, decimals=1, step=1.0):
        # Flat scale with a centered digital readout; ticks scroll continuously.
        p.setPen(QPen(QColor(46, 222, 255, 45), 5))
        p.setBrush(QColor(4, 15, 24, 220))
        p.drawRoundedRect(rect, 4, 4)
        p.setPen(QPen(QColor(74, 190, 215, 135), 1))
        p.drawRoundedRect(rect, 4, 4)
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
        p.setPen(QPen(QColor(55, 238, 255, 55), 6))
        p.setBrush(QColor(4, 30, 42, 245))
        p.drawRoundedRect(readout, 4, 4)
        p.setPen(QPen(QColor(self.CYAN), 1.35))
        p.drawRoundedRect(readout, 4, 4)
        self._text(
            p,
            readout.left() + 5,
            readout.top() + 21,
            f"{value:.{decimals}f}",
            10,
            self.CYAN,
            True,
        )
