"""Three-dimensional world-frame position and trajectory HUD."""

import math
from collections import deque

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class VehiclePositionDisplay(QWidget):
    """Render world XYZ position, altitude and recent vehicle trajectory."""

    CYAN = "#55eaff"
    MUTED = "#7395a5"
    BG = "#06121c"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._position = (0.0, 0.0, 0.0)
        self._heading = 0.0
        self._trail = deque(maxlen=1800)
        self._last_trail_position = None
        self._trail_distance = 0.025
        self.setMinimumHeight(285)
        self.setMinimumWidth(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        toolbar = QHBoxLayout()
        title = QLabel("WORLD POSITION")
        title.setStyleSheet("color:#55eaff;font:900 9px monospace;letter-spacing:2px;")
        toolbar.addWidget(title)
        toolbar.addStretch(1)
        self.clear_button = QPushButton("CLEAR PATH")
        self.clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_button.setStyleSheet(
            "QPushButton{background:#0a202c;color:#8defff;border:1px solid #28576a;"
            "padding:4px 8px;font:800 8px monospace;letter-spacing:1px;}"
            "QPushButton:hover{background:#12394a;border-color:#55eaff;}"
        )
        self.clear_button.clicked.connect(self.clear_path)
        toolbar.addWidget(self.clear_button)
        layout.addLayout(toolbar)

        self.readout = QLabel("X +0.000 M   Y +0.000 M   Z +0.000 M")
        self.readout.setStyleSheet(
            "color:#e4faff;background:#081b27;border:1px solid #1c4354;"
            "padding:6px 8px;font:800 10px 'DejaVu Sans Mono',monospace;"
            "letter-spacing:.4px;"
        )
        layout.addWidget(self.readout)

        self.scene = _WorldTrajectoryView(self)
        layout.addWidget(self.scene, 1)

        footer = QHBoxLayout()
        self.altitude_label = QLabel("ALTITUDE  +0.000 M")
        self.altitude_label.setStyleSheet(
            "color:#8cefff;font:800 8px monospace;letter-spacing:1px;"
        )
        footer.addWidget(self.altitude_label)
        footer.addStretch(1)
        self.path_label = QLabel("PATH  0.00 M")
        self.path_label.setStyleSheet(
            "color:#a7ff78;font:800 8px monospace;letter-spacing:1px;"
        )
        footer.addWidget(self.path_label)
        layout.addLayout(footer)

    def sizeHint(self):
        return QSize(560, 330)

    def set_position(self, position, heading_deg):
        """Update from the simulator's world-frame XYZ position and yaw."""
        if len(position) != 3:
            raise ValueError("position must contain world X, Y, and Z")
        values = tuple(float(value) for value in position)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("vehicle position values must be finite")
        self._position = values
        self._heading = float(heading_deg) % 360.0

        previous = self._last_trail_position
        if previous is None:
            self._trail.append(values)
            self._last_trail_position = values
        else:
            distance = math.sqrt(sum((values[i] - previous[i]) ** 2 for i in range(3)))
            if distance >= self._trail_distance:
                self._trail.append(values)
                self._last_trail_position = values

        self.readout.setText(
            f"X {values[0]:+08.3f} M    Y {values[1]:+08.3f} M    Z {values[2]:+08.3f} M"
        )
        self.altitude_label.setText(f"ALTITUDE  {values[2]:+.3f} M")
        self.path_label.setText(f"PATH  {self._path_length():.2f} M")
        self.scene.set_vehicle_state(values, self._heading, tuple(self._trail))

    def clear_path(self):
        self._trail.clear()
        self._trail.append(self._position)
        self._last_trail_position = self._position
        self.path_label.setText("PATH  0.00 M")
        self.scene.set_vehicle_state(self._position, self._heading, tuple(self._trail))

    def _path_length(self):
        points = tuple(self._trail)
        return sum(
            math.sqrt(
                sum((points[i][axis] - points[i - 1][axis]) ** 2 for axis in range(3))
            )
            for i in range(1, len(points))
        )


class _WorldTrajectoryView(QWidget):
    """Oblique 3D world grid with a luminous live marker and trajectory."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._position = (0.0, 0.0, 0.0)
        self._heading = 0.0
        self._trail = ()
        self.setMinimumHeight(205)
        self.setStyleSheet(
            "background:#04101a;border:1px solid #1b4355;border-radius:3px;"
        )

    def set_vehicle_state(self, position, heading, trail):
        self._position = position
        self._heading = heading
        self._trail = trail
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(self.BG if hasattr(self, "BG") else "#04101a"))

        background = QLinearGradient(0, 0, 0, h)
        background.setColorAt(0.0, QColor("#071a28"))
        background.setColorAt(0.58, QColor("#06131e"))
        background.setColorAt(1.0, QColor("#030b12"))
        p.fillRect(self.rect(), background)

        cx, ground_y = w * 0.5, h * 0.59
        sx = min(w / 27.0, h / 13.0) * 0.76
        sy = sx * 0.43
        sz = sx * 1.12
        current = self._position

        def project(point):
            dx = point[0] - current[0]
            dy = point[1] - current[1]
            dz = point[2] - current[2]
            return QPointF(cx + (dx - dy) * sx, ground_y + (dx + dy) * sy - dz * sz)

        # Subtle technical scan lines and world XY ground grid.
        p.setPen(QPen(QColor(50, 133, 158, 24), 1))
        for y in range(8, h, 8):
            p.drawLine(0, y, w, y)

        grid_extent = 12
        for offset in range(-grid_extent, grid_extent + 1, 2):
            major = offset % 4 == 0
            color = QColor(67, 193, 218, 78 if major else 38)
            p.setPen(QPen(color, 1.0 if major else 0.65))
            p.drawLine(
                project((current[0] + offset, current[1] - grid_extent, 0)),
                project((current[0] + offset, current[1] + grid_extent, 0)),
            )
            p.drawLine(
                project((current[0] - grid_extent, current[1] + offset, 0)),
                project((current[0] + grid_extent, current[1] + offset, 0)),
            )

        # Highlight the world axes through the current ground projection.
        origin_ground = project((current[0], current[1], 0))
        p.setPen(QPen(QColor("#ffca70"), 1.3))
        p.drawLine(
            project((current[0] - 12, current[1], 0)),
            project((current[0] + 12, current[1], 0)),
        )
        p.setPen(QPen(QColor("#55eaff"), 1.3))
        p.drawLine(
            project((current[0], current[1] - 12, 0)),
            project((current[0], current[1] + 12, 0)),
        )

        # Vertical altitude guide from ground plane to the aircraft.
        aircraft = project(current)
        p.setPen(QPen(QColor(255, 204, 112, 95), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(origin_ground, aircraft)
        p.setPen(QPen(QColor("#ffca70"), 1))
        for tick in range(1, max(2, int(math.ceil(max(current[2], 0.0))) + 1)):
            tick_point = project((current[0], current[1], float(tick)))
            p.drawLine(
                QPointF(tick_point.x() - 5, tick_point.y()),
                QPointF(tick_point.x() + 5, tick_point.y()),
            )

        # Draw the accumulated path in world coordinates, preserving altitude.
        if len(self._trail) > 1:
            path_points = [project(point) for point in self._trail]
            for index in range(1, len(path_points)):
                alpha = int(35 + 205 * index / max(1, len(path_points) - 1))
                p.setPen(
                    QPen(
                        QColor(92, 255, 191, alpha),
                        1.2,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap,
                        Qt.PenJoinStyle.RoundJoin,
                    )
                )
                p.drawLine(path_points[index - 1], path_points[index])
            p.setPen(QPen(QColor(110, 255, 194, 45), 7))
            p.drawLine(path_points[-2], path_points[-1])

        # Current vehicle marker and heading vector.
        p.setPen(QPen(QColor(85, 234, 255, 55), 10))
        p.drawEllipse(aircraft, 7, 7)
        p.setPen(QPen(QColor("#55eaff"), 1.8))
        p.setBrush(QColor(5, 34, 47, 245))
        p.drawEllipse(aircraft, 5, 5)
        p.setBrush(QColor("#eaffff"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(aircraft, 2, 2)

        heading = math.radians(self._heading)
        # World convention: +X forward, +Y right, +Z up.
        nose = (
            current[0] + math.cos(heading) * 2.0,
            current[1] + math.sin(heading) * 2.0,
            current[2],
        )
        p.setPen(
            QPen(QColor("#ffca70"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        p.drawLine(aircraft, project(nose))

        # Axis labels and compact scale cues.
        p.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
        p.setPen(QColor("#ffca70"))
        x_label = project((current[0] + 10, current[1], 0))
        p.drawText(QPointF(x_label.x() - 7, x_label.y() - 5), "X")
        p.setPen(QColor("#55eaff"))
        y_label = project((current[0], current[1] + 10, 0))
        p.drawText(QPointF(y_label.x() + 5, y_label.y() + 2), "Y")
        p.setPen(QColor("#ffca70"))
        p.drawText(QPointF(origin_ground.x() + 9, origin_ground.y() + 4), "Z / ALT")

        # Corner HUD brackets and live frame label.
        p.setPen(QPen(QColor(85, 234, 255, 135), 1.2))
        corner = 12
        for x, y, dx, dy in (
            (8, 8, 1, 1),
            (w - 8, 8, -1, 1),
            (8, h - 8, 1, -1),
            (w - 8, h - 8, -1, -1),
        ):
            p.drawLine(x, y, x + dx * corner, y)
            p.drawLine(x, y, x, y + dy * corner)
        p.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
        p.setPen(QColor("#7fa6b8"))
        p.drawText(17, h - 15, "WORLD XY PLANE  /  Z ALTITUDE")
        p.drawText(w - 98, h - 15, "LIVE TRACK")
        p.end()
