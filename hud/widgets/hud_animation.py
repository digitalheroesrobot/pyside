"""Lightweight ambient HUD animation layer shared by every application page."""

import math

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QTabWidget, QWidget


class HudAmbientOverlay(QWidget):
    """Low-intensity scan effects that sit above pages without blocking input."""

    def __init__(self, tabs):
        super().__init__(tabs)
        self.tabs = tabs
        self._phase = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self._timer.start(50)
        self.setGeometry(tabs.rect())
        self.raise_()

    def _advance(self):
        self._phase = (self._phase + 0.012) % 1.0
        self.update()

    def paintEvent(self, event):
        if self.width() < 2 or self.height() < 2:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        top = self.tabs.tabBar().height() + 2
        area = self.rect().adjusted(5, top, -5, -5)
        if area.width() < 40 or area.height() < 40:
            painter.end()
            return

        # A narrow vertical scan beam moves across the active page.
        x = area.left() + self._phase * area.width()
        beam = QLinearGradient(x - 24, 0, x + 24, 0)
        beam.setColorAt(0.0, QColor(60, 230, 255, 0))
        beam.setColorAt(0.5, QColor(60, 230, 255, 10))
        beam.setColorAt(1.0, QColor(60, 230, 255, 0))
        painter.fillRect(area, beam)

        # A slower horizontal scanline adds depth without obscuring text.
        y = area.top() + ((self._phase * 0.63 + 0.18) % 1.0) * area.height()
        painter.setPen(QPen(QColor(74, 220, 238, 16), 1))
        painter.drawLine(int(area.left()), int(y), int(area.right()), int(y))

        # Corner registration marks and a breathing status beacon.
        painter.setPen(QPen(QColor(75, 222, 231, 62), 1.2))
        length = 17
        for x0, y0, sx, sy in (
            (area.left(), area.top(), 1, 1),
            (area.right(), area.top(), -1, 1),
            (area.left(), area.bottom(), 1, -1),
            (area.right(), area.bottom(), -1, -1),
        ):
            painter.drawLine(int(x0), int(y0), int(x0 + sx * length), int(y0))
            painter.drawLine(int(x0), int(y0), int(x0), int(y0 + sy * length))

        pulse = 0.5 + 0.5 * math.sin(self._phase * math.tau * 8)
        beacon = QColor(86, 245, 207, int(70 + pulse * 75))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(beacon)
        painter.drawEllipse(int(area.right() - 7), int(area.top() + 10), 4, 4)
        painter.end()


class HudAnimatedTabWidget(QTabWidget):
    """Tab container that keeps a subtle HUD scan layer over every page."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hud_overlay = HudAmbientOverlay(self)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._hud_overlay.setGeometry(self.rect())
        self._hud_overlay.raise_()

    def showEvent(self, event):
        super().showEvent(event)
        self._hud_overlay.setGeometry(self.rect())
        self._hud_overlay.raise_()
