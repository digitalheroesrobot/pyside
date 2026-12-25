"""High-visibility primary flight display for the AEROS UAV flight deck."""

import math

from PySide6.QtCore import Qt, QRectF, QSize, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF, QLinearGradient
from PySide6.QtWidgets import QSizePolicy, QWidget


class PrimaryFlightDisplay(QWidget):
    """Attitude-centered PFD driven by the simulator's vehicle-state snapshot."""

    BG = "#07121b"
    PANEL = "#0b1b27"
    PANEL_ALT = "#0e2431"
    GRID = "#294653"
    TEXT = "#e8f2f5"
    MUTED = "#7895a3"
    CYAN = "#55e1d2"
    YELLOW = "#ffd45a"
    GREEN = "#70e0a0"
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
        p.fillRect(self.rect(), QColor(self.BG))

        # Instrument bezel and compact operational header.
        self._rounded_panel(p, QRectF(1, 1, w - 2, h - 2), self.PANEL, "#3a6170", 11)
        header_gradient = QLinearGradient(0, 2, 0, 43)
        header_gradient.setColorAt(0.0, QColor("#173746"))
        header_gradient.setColorAt(1.0, QColor("#0c202b"))
        p.fillRect(QRectF(2, 2, w - 4, 42), header_gradient)
        p.setPen(QPen(QColor(self.CYAN), 1.8))
        p.drawEllipse(QPointF(22, 22), 12, 12)
        p.drawLine(QPointF(22, 12), QPointF(22, 32))
        p.drawLine(QPointF(12, 22), QPointF(32, 22))
        p.setPen(QPen(QColor(self.YELLOW), 2.2))
        p.drawLine(QPointF(17, 22), QPointF(27, 22))
        self._text(p, 43, 20, "AEROS  /  PRIMARY FLIGHT", 10, self.TEXT, True)
        self._text(
            p, 43, 33, "ATTITUDE  ·  NAVIGATION  ·  FLIGHT STATE", 7, self.MUTED, True
        )
        status_color = self.YELLOW if self._armed else self.MUTED
        status_fill = "#3a3020" if self._armed else "#172c36"
        self._rounded_panel(
            p, QRectF(w - 180, 9, 169, 28), status_fill, status_color, 13
        )
        self._text(
            p,
            w - 171,
            27,
            ("● ARMED  /  " if self._armed else "○ STANDBY  /  ") + self._flight_mode,
            8,
            status_color,
            True,
        )
        p.setPen(QPen(QColor(self.GRID), 1))
        p.drawLine(10, 45, w - 10, 45)

        # Geometry is responsive: reserve fixed side tapes, give the attitude
        # indicator the remaining width, and keep the heading ribbon below it.
        top = 63
        bottom = h - 96
        center_y = (top + bottom) * 0.5
        tape_w = max(68.0, min(82.0, w * 0.17))
        gap = 18.0
        left_x = 11.0
        right_x = w - tape_w - 9.0
        attitude_left = left_x + tape_w + gap
        attitude_right = right_x - gap
        attitude_w = max(120.0, attitude_right - attitude_left)
        cx = (attitude_left + attitude_right) * 0.5
        cy = center_y
        attitude_h = max(150.0, bottom - top - 18.0)
        attitude_rect = QRectF(
            cx - attitude_w / 2, cy - attitude_h / 2, attitude_w, attitude_h
        )

        # Attitude indicator: moving horizon, pitch ladder and fixed aircraft symbol.
        p.save()
        p.setClipRect(attitude_rect)
        p.translate(cx, cy)
        p.rotate(-self._roll)
        p.translate(0, self._pitch * attitude_h / 48.0)
        sky = QLinearGradient(0, -h, 0, 0)
        sky.setColorAt(0.0, QColor("#277fa7"))
        sky.setColorAt(1.0, QColor("#145071"))
        ground = QLinearGradient(0, 0, 0, h)
        ground.setColorAt(0.0, QColor("#876347"))
        ground.setColorAt(1.0, QColor("#49372e"))
        p.fillRect(QRectF(-w, -h, 2 * w, h), sky)
        p.fillRect(QRectF(-w, 0, 2 * w, h), ground)
        p.setPen(QPen(QColor("#f4f6f2"), 1.8))
        p.drawLine(-w, 0, w, 0)
        for degrees in range(-40, 41, 5):
            if degrees == 0:
                continue
            yy = -degrees * attitude_h / 48.0
            major = degrees % 10 == 0
            half = attitude_w * (0.19 if major else 0.11)
            p.setPen(QPen(QColor("#f1f4f2"), 1.3 if major else 0.9))
            p.drawLine(QPointF(-half, yy), QPointF(-7, yy))
            p.drawLine(QPointF(7, yy), QPointF(half, yy))
            if major:
                self._text(p, -half - 22, yy + 3, abs(degrees), 7, "#f3f5f1")
                self._text(p, half + 9, yy + 3, abs(degrees), 7, "#f3f5f1")
        p.restore()
        self._rounded_panel(p, attitude_rect, Qt.GlobalColor.transparent, "#7d9aa5", 4)

        # Bank-angle scale and roll pointer.
        p.setPen(QPen(QColor("#f5f7f5"), 1.5))
        for angle in (-60, -45, -30, -20, 0, 20, 30, 45, 60):
            p.save()
            p.translate(cx, attitude_rect.top() + 9)
            p.rotate(angle)
            length = 10 if angle in (-60, -30, 0, 30, 60) else 6
            p.drawLine(0, 0, 0, length)
            p.restore()
        p.save()
        p.translate(cx, attitude_rect.top() + 9)
        p.rotate(self._roll)
        p.setPen(QPen(QColor(self.YELLOW), 2))
        p.setBrush(QColor(self.YELLOW))
        p.drawPolygon(QPolygonF([QPointF(0, 1), QPointF(-6, 11), QPointF(6, 11)]))
        p.restore()

        # Fixed miniature-aircraft reference symbol.
        p.setPen(
            QPen(QColor(self.YELLOW), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        p.drawLine(QPointF(cx - 34, cy), QPointF(cx - 10, cy))
        p.drawLine(QPointF(cx + 10, cy), QPointF(cx + 34, cy))
        p.drawLine(QPointF(cx, cy - 7), QPointF(cx, cy + 8))
        p.setBrush(QColor(self.YELLOW))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(
            QPolygonF(
                [QPointF(cx - 5, cy - 5), QPointF(cx + 5, cy - 5), QPointF(cx, cy + 3)]
            )
        )

        # Left tape: true simulator horizontal speed, explicitly not IAS.
        self._draw_tape(
            p,
            QRectF(left_x, top + 13, tape_w, bottom - top - 8),
            "GS",
            self._ground_speed,
            1.0,
            0.0,
            "m/s",
            decimals=1,
            direction=-1,
        )

        # Right tape: geometric height above the local simulation origin.
        self._draw_tape(
            p,
            QRectF(right_x, top + 13, tape_w, bottom - top - 8),
            "ALT",
            self._altitude,
            1.0,
            0.0,
            "m",
            decimals=2,
            direction=-1,
        )

        # Vertical speed scale sits immediately inside the altitude tape edge.
        vsi_x = right_x - 9
        vsi_top = top + 28
        vsi_bottom = bottom - 10
        vsi_mid = (vsi_top + vsi_bottom) * 0.5
        vsi_height = vsi_bottom - vsi_top
        p.setPen(QPen(QColor("#668491"), 1))
        p.drawLine(QPointF(vsi_x, vsi_top), QPointF(vsi_x, vsi_bottom))
        for value in (-2, -1, 0, 1, 2):
            yy = vsi_mid - value * vsi_height / 5.0
            p.drawLine(QPointF(vsi_x - 4, yy), QPointF(vsi_x, yy))
        vsi_pos = max(-2.0, min(2.0, self._vertical_speed))
        vsi_tip = vsi_mid - vsi_pos * vsi_height / 5.0
        p.setPen(QPen(QColor(self.CYAN), 2))
        p.drawLine(QPointF(vsi_x - 1, vsi_mid), QPointF(vsi_x - 1, vsi_tip))
        p.setBrush(QColor(self.CYAN))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(vsi_x - 1, vsi_tip), 3, 3)

        # HSI: rotating compass rose with a fixed lubber line and heading readout.
        hsi_size = 72.0
        hsi_cx = w * 0.5
        hsi_cy = h - 53.0
        hsi_radius = hsi_size * 0.5
        p.setPen(QPen(QColor("#426372"), 1.2))
        p.setBrush(QColor("#091923"))
        p.drawEllipse(QPointF(hsi_cx, hsi_cy), hsi_radius, hsi_radius)
        p.save()
        p.translate(hsi_cx, hsi_cy)
        p.rotate(-self._heading)
        p.setPen(QPen(QColor("#b9cbd1"), 1))
        for degree in range(0, 360, 5):
            major = degree % 30 == 0
            medium = degree % 10 == 0
            outer = hsi_radius - 4
            inner = outer - (10 if major else 6 if medium else 3)
            angle = math.radians(degree)
            p.drawLine(
                QPointF(math.sin(angle) * inner, -math.cos(angle) * inner),
                QPointF(math.sin(angle) * outer, -math.cos(angle) * outer),
            )
            if major:
                label = {0: "N", 90: "E", 180: "S", 270: "W"}.get(
                    degree, f"{degree // 10:02d}"
                )
                self._text(
                    p,
                    math.sin(angle) * (hsi_radius - 21) - 8,
                    -math.cos(angle) * (hsi_radius - 21) + 3,
                    label,
                    7,
                    self.CYAN if degree == 0 else self.TEXT,
                    True,
                )
        p.restore()
        # Fixed aircraft heading reference.
        p.setPen(QPen(QColor(self.YELLOW), 2))
        p.drawLine(
            QPointF(hsi_cx, hsi_cy - hsi_radius - 2),
            QPointF(hsi_cx, hsi_cy - hsi_radius + 9),
        )
        p.setBrush(QColor(self.YELLOW))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(
            QPolygonF(
                [
                    QPointF(hsi_cx - 5, hsi_cy - hsi_radius + 8),
                    QPointF(hsi_cx + 5, hsi_cy - hsi_radius + 8),
                    QPointF(hsi_cx, hsi_cy - hsi_radius + 15),
                ]
            )
        )
        heading_box = QRectF(hsi_cx - 26, hsi_cy - 12, 52, 24)
        p.setPen(QPen(QColor(self.CYAN), 1))
        p.setBrush(QColor("#102b38"))
        p.drawRoundedRect(heading_box, 4, 4)
        self._text(
            p,
            heading_box.left() + 5,
            heading_box.top() + 16,
            f"{self._heading:03.0f}°",
            9,
            self.CYAN,
            True,
        )

        # Compact numeric attitude and vertical-speed readouts flank the HSI.
        footer_y = h - 43
        self._text(p, 13, footer_y - 4, f"ROLL  {self._roll:+.1f}°", 8, self.TEXT, True)
        self._text(
            p, 13, footer_y + 12, f"PITCH {self._pitch:+.1f}°", 8, self.TEXT, True
        )
        self._text(
            p,
            w - 126,
            footer_y - 4,
            f"V/S {self._vertical_speed:+.2f}",
            8,
            self.CYAN,
            True,
        )
        self._text(p, w - 126, footer_y + 12, "m/s  ·  SIM", 7, self.MUTED, True)

    def _draw_tape(
        self, p, rect, title, value, scale, minimum, unit, decimals=1, direction=1
    ):
        self._rounded_panel(p, rect, "#0a1b26", "#426372", 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.CYAN))
        p.drawEllipse(QPointF(rect.left() + 8, rect.top() + 10), 2.3, 2.3)
        self._text(p, rect.left() + 14, rect.top() + 13, title, 8, self.TEXT, True)
        self._text(
            p, rect.left() + 6, rect.top() + 27, unit.upper(), 7, self.MUTED, True
        )
        center_y = rect.center().y()
        spacing = 24.0
        step = 1.0 if "GS" in title else 0.5
        base = math.floor(value / step) * step
        for index in range(-4, 5):
            tick_value = base + index * step
            y = center_y + index * spacing * direction
            if y < rect.top() + 18 or y > rect.bottom() - 18:
                continue
            p.setPen(QPen(QColor("#9bb0b8"), 1))
            p.drawLine(QPointF(rect.right() - 13, y), QPointF(rect.right() - 5, y))
            label = f"{tick_value:.0f}" if "GS" in title else f"{tick_value:.1f}"
            self._text(p, rect.left() + 4, y - 4, label, 7, "#dce8eb")
        box = QRectF(rect.left() + 1, center_y - 17, rect.width() - 2, 34)
        p.setPen(QPen(QColor(self.CYAN), 1.5))
        p.setBrush(QColor("#10313a"))
        p.drawRoundedRect(box, 3, 3)
        current = f"{value:.{decimals}f}"
        self._text(p, box.left() + 8, box.top() + 22, current, 10, self.CYAN, True)
