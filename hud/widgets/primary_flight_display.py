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
        """Render a full-frame FPV image with a restrained military camera HUD."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w, h = self.width(), self.height()
        frame = QRectF(0, 0, w, h)

        # The live drone-mounted camera occupies the complete display surface.
        if not self._camera_image.isNull():
            p.drawImage(frame, self._camera_image)
        else:
            p.fillRect(frame, QColor("#071018"))
            p.setPen(QPen(QColor(180, 220, 230, 28), 1))
            for x in range(0, w, 32):
                p.drawLine(x, 0, x, h)
            for y in range(0, h, 32):
                p.drawLine(0, y, w, y)
            p.setPen(QPen(QColor(225, 240, 245, 150), 1))
            p.drawText(
                frame, Qt.AlignmentFlag.AlignCenter, "FPV CAMERA / WAITING FOR VIDEO"
            )

        # Subtle edge shading preserves legibility without obscuring the camera.
        shade = QLinearGradient(0, 0, 0, h)
        shade.setColorAt(0.0, QColor(0, 0, 0, 150))
        shade.setColorAt(0.22, QColor(0, 0, 0, 12))
        shade.setColorAt(0.70, QColor(0, 0, 0, 8))
        shade.setColorAt(1.0, QColor(0, 0, 0, 170))
        p.fillRect(frame, shade)

        white = QColor("#f2f7f4")
        dim = QColor(white.red(), white.green(), white.blue(), 145)
        green = QColor("#b9f4c8")
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(white.red(), white.green(), white.blue(), 190), 1))
        p.drawRect(QRectF(5.5, 5.5, w - 11, h - 11))

        # Four separated viewfinder corners.
        corner = max(18, min(30, int(min(w, h) * 0.075)))
        p.setPen(QPen(white, 1.6))
        for x, y, sx, sy in (
            (10, 10, 1, 1),
            (w - 10, 10, -1, 1),
            (10, h - 10, 1, -1),
            (w - 10, h - 10, -1, -1),
        ):
            p.drawLine(QPointF(x, y), QPointF(x + sx * corner, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + sy * corner))

        # Top mission/status strip.
        p.fillRect(QRectF(12, 12, w - 24, 30), QColor(0, 0, 0, 112))
        self._text(p, 20, 31, "AEROS  /  EO-FPV", 8, white, True)
        self._text(
            p,
            132,
            31,
            "REC  ●" if self._armed else "LIVE  /  STANDBY",
            8,
            green if self._armed else white,
            True,
        )
        self._text(
            p,
            w - 154,
            31,
            f"MODE  {self._flight_mode}",
            8,
            white,
            True,
        )

        # Compact live telemetry blocks; values come directly from the simulator.
        def readout(x, y, label, value, unit=""):
            self._text(p, x, y, label, 7, dim, True)
            self._text(p, x, y + 17, f"{value}{unit}", 11, green, True)

        left_x = 20
        right_x = max(w - 104, w * 0.73)
        readout(left_x, 66, "ALTITUDE", f"{self._altitude:+.1f}", " m")
        readout(left_x, 111, "GROUND SPEED", f"{self._ground_speed:.1f}", " m/s")
        readout(left_x, 156, "VERTICAL SPEED", f"{self._vertical_speed:+.2f}", " m/s")
        readout(right_x, 66, "HEADING", f"{self._heading:03.0f}", "°")
        readout(right_x, 111, "ROLL", f"{self._roll:+.1f}", "°")
        readout(right_x, 156, "PITCH", f"{self._pitch:+.1f}", "°")

        # Center aiming reticle: fixed to the camera frame, not animated.
        cx, cy = w * 0.5, h * 0.51
        p.setPen(QPen(QColor(white.red(), white.green(), white.blue(), 205), 1))
        arm = max(10, min(19, int(min(w, h) * 0.045)))
        gap = max(5, int(arm * 0.55))
        p.drawLine(QPointF(cx - arm - gap, cy), QPointF(cx - gap, cy))
        p.drawLine(QPointF(cx + gap, cy), QPointF(cx + arm + gap, cy))
        p.drawLine(QPointF(cx, cy - arm - gap), QPointF(cx, cy - gap))
        p.drawLine(QPointF(cx, cy + gap), QPointF(cx, cy + arm + gap))
        p.drawEllipse(QPointF(cx, cy), 2.2, 2.2)
        p.drawEllipse(QPointF(cx, cy), 11, 11)

        # Small range ticks along the lower edge and a heading scale.
        scale_y = h - 43
        p.fillRect(QRectF(12, h - 54, w - 24, 40), QColor(0, 0, 0, 128))
        center = w * 0.5
        p.setPen(QPen(dim, 1))
        p.drawLine(QPointF(20, scale_y), QPointF(w - 20, scale_y))
        pixels_per_degree = min(2.0, (w - 48) / 90.0)
        for delta in range(-45, 46, 5):
            x = center + delta * pixels_per_degree
            if x < 20 or x > w - 20:
                continue
            major = delta % 15 == 0
            p.drawLine(
                QPointF(x, scale_y),
                QPointF(x, scale_y - (9 if major else 4)),
            )
            if major:
                value = int(round((self._heading + delta) / 5.0) * 5) % 360
                label = {0: "N", 90: "E", 180: "S", 270: "W"}.get(value, f"{value:03d}")
                self._text(p, x - 9, scale_y - 13, label, 7, white, True)
        p.setPen(QPen(green, 1.5))
        p.drawLine(QPointF(center, scale_y - 12), QPointF(center, scale_y + 3))

        # Bottom-left/right camera telemetry labels.
        self._text(
            p,
            20,
            h - 20,
            f"R {self._roll:+.1f}°   P {self._pitch:+.1f}°",
            7,
            white,
            True,
        )
        self._text(
            p,
            w - 112,
            h - 20,
            "UAV-01  /  SIM",
            7,
            white,
            True,
        )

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
