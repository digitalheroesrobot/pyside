"""Compact aviation-style primary flight display for the AEROS flight deck."""

from PySide6.QtCore import Qt, QRectF, QSize, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget


class PrimaryFlightDisplay(QWidget):
    """Attitude-centered PFD with air-data tapes and a heading scale."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._roll = 0.0
        self._pitch = 0.0
        self._heading = 0.0
        self._ground_speed = 0.0
        self._altitude = 0.0
        self._vertical_speed = 0.0
        self.setMinimumHeight(310)
        self.setMinimumWidth(330)
        self.setSizePolicy(
            self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy()
        )

    def set_flight_data(
        self, roll, pitch, heading, ground_speed, altitude, vertical_speed
    ):
        self._roll = float(roll)
        self._pitch = float(pitch)
        self._heading = float(heading) % 360.0
        self._ground_speed = max(0.0, float(ground_speed))
        self._altitude = float(altitude)
        self._vertical_speed = float(vertical_speed)
        self.update()

    @staticmethod
    def _text(p, x, y, value, size=9, color="#dceaf0", bold=False, align=None):
        p.setFont(
            QFont(
                "DejaVu Sans Mono",
                size,
                QFont.Weight.Bold if bold else QFont.Weight.Normal,
            )
        )
        p.setPen(QColor(color))
        if align is None:
            p.drawText(int(x), int(y), str(value))
        else:
            p.drawText(QRectF(x, y - size - 3, 58, size + 7), align, str(value))

    def sizeHint(self):
        return QSize(390, 330)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#08131c"))

        # Instrument frame and header.
        p.setPen(QPen(QColor("#294653"), 1))
        p.setBrush(QColor("#0b1923"))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 8, 8)
        self._text(p, 13, 20, "PFD  /  PRIMARY FLIGHT DISPLAY", 8, "#79a0ad", True)
        self._text(p, w - 82, 20, "SIM  •  30 Hz", 8, "#e2bd72", True)

        # Main attitude indicator: pitch ladder rotates with bank and moves with pitch.
        cx = w * 0.5
        cy = h * 0.47
        radius = min(w * 0.31, h * 0.31)
        horizon_w = min(w * 0.56, 230)
        horizon_h = min(h * 0.47, 150)
        horizon = QRectF(cx - horizon_w / 2, cy - horizon_h / 2, horizon_w, horizon_h)

        p.save()
        p.setClipRect(horizon)
        p.translate(cx, cy)
        p.rotate(-self._roll)
        pitch_offset = max(-45.0, min(45.0, self._pitch)) * horizon_h / 35.0
        p.translate(0, pitch_offset)
        p.fillRect(QRectF(-w, -h, 2 * w, h), QColor("#174b70"))
        p.fillRect(QRectF(-w, 0, 2 * w, h), QColor("#76543b"))
        p.setPen(QPen(QColor("#f0f5f6"), 1.5))
        p.drawLine(-w, 0, w, 0)
        for deg in range(-30, 31, 5):
            if deg == 0:
                continue
            yy = -deg * horizon_h / 35.0
            half = 23 if deg % 10 == 0 else 12
            p.setPen(QPen(QColor("#e5edf0"), 1.2))
            p.drawLine(-half, int(yy), -7, int(yy))
            p.drawLine(7, int(yy), half, int(yy))
            if deg % 10 == 0:
                self._text(p, -half - 20, yy + 3, abs(deg), 7, "#e5edf0")
                self._text(p, half + 8, yy + 3, abs(deg), 7, "#e5edf0")
        p.restore()

        p.setPen(QPen(QColor("#5e8492"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(horizon, 4, 4)

        # Bank scale and fixed aircraft reference symbol.
        p.setPen(QPen(QColor("#e6eff2"), 1.5))
        for angle in (-60, -45, -30, -20, 0, 20, 30, 45, 60):
            p.save()
            p.translate(cx, cy - horizon_h / 2 - 7)
            p.rotate(angle)
            length = 10 if angle % 30 == 0 else 6
            p.drawLine(0, 0, 0, length)
            p.restore()
        p.setPen(QPen(QColor("#f2c94c"), 2.2))
        p.drawLine(int(cx - 31), int(cy), int(cx - 9), int(cy))
        p.drawLine(int(cx + 9), int(cy), int(cx + 31), int(cy))
        p.drawLine(int(cx), int(cy - 6), int(cx), int(cy + 7))
        p.setBrush(QColor("#f2c94c"))
        p.drawPolygon(
            QPolygonF(
                [
                    QPointF(cx - 5, cy - horizon_h / 2 - 2),
                    QPointF(cx + 5, cy - horizon_h / 2 - 2),
                    QPointF(cx, cy - horizon_h / 2 + 6),
                ]
            )
        )

        # Left tape: ground speed (not IAS; no pitot sensor is modeled).
        tape_y = 43
        tape_h = horizon_h + 22
        left_x = 10
        self._text(p, left_x + 3, 38, "GS", 8, "#80a7b5", True)
        p.setPen(QPen(QColor("#355563"), 1))
        p.setBrush(QColor("#0d202b"))
        p.drawRoundedRect(QRectF(left_x, tape_y, 49, tape_h), 4, 4)
        for i in range(-3, 4):
            value = max(0, int(round(self._ground_speed / 2.0) * 2 + i * 2))
            yy = cy - i * 20
            p.setPen(QPen(QColor("#8da9b4"), 1))
            p.drawLine(left_x + 34, int(yy), left_x + 43, int(yy))
            self._text(p, left_x + 4, yy + 3, f"{value:02d}", 8, "#dceaf0")
        p.setPen(QPen(QColor("#55dfd1"), 1.4))
        p.setBrush(QColor("#102e35"))
        p.drawRect(QRectF(left_x + 1, cy - 12, 48, 24))
        self._text(
            p, left_x + 5, cy + 4, f"{self._ground_speed:4.1f}", 9, "#70f0df", True
        )

        # Right tape: altitude and vertical speed.
        right_x = w - 62
        self._text(p, right_x + 4, 38, "ALT", 8, "#80a7b5", True)
        p.setPen(QPen(QColor("#355563"), 1))
        p.setBrush(QColor("#0d202b"))
        p.drawRoundedRect(QRectF(right_x, tape_y, 51, tape_h), 4, 4)
        for i in range(-3, 4):
            value = self._altitude + i * 2.0
            yy = cy - i * 20
            p.setPen(QPen(QColor("#8da9b4"), 1))
            p.drawLine(right_x + 4, int(yy), right_x + 12, int(yy))
            self._text(p, right_x + 15, yy + 3, f"{value:4.0f}", 8, "#dceaf0")
        p.setPen(QPen(QColor("#55dfd1"), 1.4))
        p.setBrush(QColor("#102e35"))
        p.drawRect(QRectF(right_x, cy - 12, 51, 24))
        self._text(p, right_x + 4, cy + 4, f"{self._altitude:4.1f}", 9, "#70f0df", True)

        # Compact vertical-speed pointer on the far right.
        vsi_x = w - 7
        vsi_center = cy
        p.setPen(QPen(QColor("#668491"), 1))
        p.drawLine(vsi_x, int(vsi_center - 43), vsi_x, int(vsi_center + 43))
        for mark in (-40, -20, 0, 20, 40):
            p.drawLine(vsi_x - 4, int(vsi_center - mark), vsi_x, int(vsi_center - mark))
        vsi_offset = max(-40.0, min(40.0, self._vertical_speed * 20.0))
        p.setPen(QPen(QColor("#f2c94c"), 2))
        p.drawLine(vsi_x - 1, int(vsi_center), vsi_x - 1, int(vsi_center - vsi_offset))

        # Heading tape, centered on current heading.
        heading_y = h - 37
        self._text(p, cx - 30, h - 7, f"HDG {self._heading:03.0f}°", 9, "#70f0df", True)
        p.setPen(QPen(QColor("#355563"), 1))
        p.drawLine(int(cx - 92), int(heading_y), int(cx + 92), int(heading_y))
        for delta in range(-90, 91, 10):
            x = cx + delta
            p.drawLine(
                int(x),
                int(heading_y - (8 if delta % 30 == 0 else 4)),
                int(x),
                int(heading_y + 3),
            )
            if delta % 30 == 0:
                hdg = int(round((self._heading + delta) / 10.0) * 10) % 360
                label = (
                    "N"
                    if hdg == 0
                    else "E"
                    if hdg == 90
                    else "S"
                    if hdg == 180
                    else "W"
                    if hdg == 270
                    else f"{hdg:03d}"
                )
                self._text(p, x - 12, heading_y - 10, label, 7, "#b9cbd2")
        p.setPen(QPen(QColor("#f2c94c"), 2))
        p.drawLine(int(cx), int(heading_y - 3), int(cx), int(heading_y + 8))

        # Pitch, bank, and vertical-rate readouts remain explicit and legible.
        self._text(
            p, 14, h - 48, f"V/S {self._vertical_speed:+.1f}", 8, "#dceaf0", True
        )
        self._text(p, w - 104, h - 48, f"ROLL {self._roll:+.0f}°", 8, "#dceaf0", True)
        p.end()
