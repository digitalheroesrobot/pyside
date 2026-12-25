"""Compact battery annunciator for the flight-deck masthead."""

from PySide6.QtCore import Qt, QSize, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


class BatteryStatusWidget(QWidget):
    """High-visibility state-of-charge indicator with a drawn battery glyph."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._soc = 86
        self.setFixedSize(148, 48)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("Battery state of charge")
        self.setAccessibleDescription("86 percent simulated battery charge")

    def sizeHint(self):
        return QSize(148, 48)

    def set_charge(self, percent):
        value = float(percent)
        if not 0.0 <= value <= 100.0:
            raise ValueError("battery state of charge must be between 0 and 100")
        self._soc = value
        self.setAccessibleDescription(
            f"{value:.0f} percent simulated battery charge"
        )
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(), QColor("#0b1721"))

            if self._soc <= 12:
                accent = QColor("#ff6b68")
                status = "LOW"
            elif self._soc <= 25:
                accent = QColor("#f0c56b")
                status = "RESERVE"
            else:
                accent = QColor("#55dfd1")
                status = "NORMAL"

            painter.setPen(QPen(QColor("#294451"), 1))
            painter.setBrush(QColor("#101f2a"))
            painter.drawRoundedRect(QRectF(0.5, 0.5, 147, 47), 6, 6)

            # Battery outline and terminal.
            body = QRectF(11, 15, 33, 18)
            painter.setPen(QPen(QColor("#9ab0bb"), 1.4))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(body, 2.5, 2.5)
            painter.drawRoundedRect(QRectF(44.5, 20, 3.5, 8), 1, 1)

            inner = QRectF(14, 18, 27, 12)
            painter.fillRect(inner, QColor("#263a45"))
            fill_width = inner.width() * self._soc / 100.0
            if fill_width > 0:
                painter.fillRect(
                    QRectF(inner.left(), inner.top(), fill_width, inner.height()),
                    accent,
                )

            painter.setPen(QColor("#e8f2f5"))
            painter.setFont(QFont("DejaVu Sans Mono", 17, QFont.Weight.Bold))
            painter.drawText(
                QRectF(54, 5, 82, 27),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"{self._soc:.0f}%",
            )
            painter.setPen(QColor("#7895a3"))
            painter.setFont(QFont("DejaVu Sans", 7, QFont.Weight.Bold))
            painter.drawText(55, 39, "BATTERY  /  SIM")
            painter.setPen(accent)
            painter.drawEllipse(QRectF(133, 34, 5, 5))
            painter.setPen(accent)
            painter.setFont(QFont("DejaVu Sans", 6, QFont.Weight.Bold))
            painter.drawText(103, 39, status)
        finally:
            if painter.isActive():
                painter.end()
