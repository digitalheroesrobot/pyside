"""Reusable wireframe-drone HUD primitives."""

import math

from PySide6.QtCore import Qt, QPointF, QRectF, QTimer, QElapsedTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)


class DroneWireframeView(QWidget):
    """Perspective-projected, attitude-driven quadrotor wireframe display."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.telemetry = {}
        self.phase = 0.0
        self._prop_angles = [0.0, 0.0, 0.0, 0.0]
        self.setMinimumSize(420, 350)

    def set_telemetry(self, data):
        self.telemetry = dict(data or {})
        self.phase += 0.025
        motor_speeds = self.telemetry.get("motor_omega", (0, 0, 0, 0))
        for index, omega in enumerate(motor_speeds[:4]):
            self._prop_angles[index] += float(omega) / 30.0
        self.update()

    @staticmethod
    def _rotate(point, roll, pitch, yaw):
        x, y, z = point
        cr, sr = math.cos(roll), math.sin(roll)
        cp, sp = math.cos(pitch), math.sin(pitch)
        cy, sy = math.cos(yaw), math.sin(yaw)
        y, z = y * cr - z * sr, y * sr + z * cr
        x, z = x * cp + z * sp, -x * sp + z * cp
        return (x * cy - y * sy, x * sy + y * cy, z)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w * 0.5, h * 0.49
        radius = min(w * 0.39, h * 0.39)
        p.fillRect(self.rect(), QColor("#030b14"))

        # Restrained technical rings and radial reference marks.
        p.setBrush(Qt.BrushStyle.NoBrush)
        for r, alpha in ((radius * 0.94, 85), (radius * 0.78, 50), (radius * 0.58, 35)):
            p.setPen(QPen(QColor(42, 158, 194, alpha), 1, Qt.PenStyle.DashLine))
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(QPen(QColor(42, 132, 162, 55), 1))
        p.drawLine(QPointF(cx - radius, cy), QPointF(cx + radius, cy))
        p.drawLine(QPointF(cx, cy - radius), QPointF(cx, cy + radius))
        for deg in range(0, 360, 15):
            a = math.radians(deg)
            r1, r2 = radius * 0.90, radius * (0.96 if deg % 45 else 1.02)
            p.drawLine(
                QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                QPointF(cx + math.cos(a) * r2, cy + math.sin(a) * r2),
            )

        roll, pitch, yaw = self.telemetry.get("euler", (0, 0, 0))
        points = {
            "body_front": (0.62, 0, 0.02),
            "body_back": (-0.48, 0, -0.02),
            "body_left": (0, -0.32, 0),
            "body_right": (0, 0.32, 0),
            "motor_fl": (0.78, -1.35, 0.04),
            "motor_fr": (0.78, 1.35, 0.04),
            "motor_rl": (-0.78, -1.35, 0.04),
            "motor_rr": (-0.78, 1.35, 0.04),
            "camera": (0.82, 0, -0.32),
            "tail": (-1.05, 0, 0.02),
        }
        scale = radius * 0.48

        def project(name):
            x, y, z = self._rotate(points[name], roll, pitch, yaw)
            perspective = 1.0 / max(0.55, 1.0 + z * 0.10)
            return QPointF(
                cx + x * scale * perspective,
                cy - y * scale * perspective - z * scale * 0.75,
            )

        edges = [
            ("body_front", "body_left"),
            ("body_left", "body_back"),
            ("body_back", "body_right"),
            ("body_right", "body_front"),
            ("motor_fl", "body_front"),
            ("motor_fr", "body_front"),
            ("motor_rl", "body_back"),
            ("motor_rr", "body_back"),
            ("body_left", "body_right"),
            ("body_front", "camera"),
            ("body_back", "tail"),
        ]
        cyan = QColor("#56dfff")
        # Soft glow under-stroke followed by crisp technical linework.
        for a, b in edges:
            pa, pb = project(a), project(b)
            p.setPen(
                QPen(
                    QColor(33, 180, 255, 38),
                    7,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            p.drawLine(pa, pb)
            p.setPen(
                QPen(
                    QColor(72, 221, 255, 225),
                    1.7,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            p.drawLine(pa, pb)

        # Motor housings and propeller discs.
        motor_names = ("motor_fl", "motor_fr", "motor_rl", "motor_rr")
        for i, name in enumerate(motor_names):
            center = project(name)
            p.setPen(QPen(QColor("#8cecff"), 1.5))
            p.setBrush(QColor(7, 43, 62, 210))
            p.drawEllipse(center, 8, 8)
            p.setPen(QPen(QColor(75, 207, 255, 125), 1, Qt.PenStyle.DashLine))
            p.drawEllipse(center, 19, 19)
            angle = self._prop_angles[i]
            p.setPen(QPen(QColor(113, 230, 255, 170), 1.2))
            for blade in range(2):
                a = angle + blade * math.pi
                p.drawLine(
                    center,
                    QPointF(
                        center.x() + math.cos(a) * 17, center.y() + math.sin(a) * 17
                    ),
                )
        # Camera gimbal and front-facing lens.
        camera = project("camera")
        p.setPen(QPen(QColor("#b3f6ff"), 1.4))
        p.setBrush(QColor("#0b3042"))
        p.drawEllipse(camera, 7, 7)
        p.setBrush(QColor("#55eaff"))
        p.drawEllipse(camera, 2.5, 2.5)

        # Front direction marker and live attitude labels.
        p.setPen(QPen(QColor("#69f2db"), 1.4))
        p.drawLine(QPointF(cx, cy - radius * 0.98), QPointF(cx, cy - radius * 0.86))
        p.setFont(QFont("DejaVu Sans Mono", 8, QFont.Weight.Bold))
        p.setPen(QColor("#91cbd9"))
        p.drawText(
            QRectF(cx - 35, cy - radius - 19, 70, 14),
            Qt.AlignmentFlag.AlignCenter,
            "NOSE / +X",
        )
        p.setPen(QColor("#55eaff"))
        p.drawText(
            QRectF(12, h - 26, w - 24, 14),
            Qt.AlignmentFlag.AlignCenter,
            f"ROLL {math.degrees(roll):+05.1f}°   PITCH {math.degrees(pitch):+05.1f}°   YAW {math.degrees(yaw) % 360:05.1f}°",
        )
        p.end()


class HudDataPanel(QFrame):
    """Reusable compact panel for live drone-state values."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName("WireframeDataPanel")
        self.setStyleSheet("""
            QFrame#WireframeDataPanel {background:rgba(5,18,29,235);border:1px solid #17465a;border-radius:5px;}
            QLabel {background:transparent;}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 9)
        layout.setSpacing(5)
        head = QLabel(title.upper())
        head.setStyleSheet(
            "color:#70dff2;font-size:9px;font-weight:900;letter-spacing:1.3px;"
        )
        layout.addWidget(head)
        self.rows = {}
        self.bars = {}
        self.layout_box = layout

    def add_value(self, key, label, value="--", unit=""):
        row = QHBoxLayout()
        name = QLabel(label.upper())
        name.setStyleSheet("color:#6e94a7;font-size:8px;font-weight:800;")
        val = QLabel(str(value))
        val.setStyleSheet("color:#d9f7ff;font-size:10px;font-weight:900;")
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        unit_label = QLabel(unit)
        unit_label.setStyleSheet("color:#5e9bad;font-size:7px;font-weight:800;")
        row.addWidget(name)
        row.addStretch()
        row.addWidget(val)
        row.addWidget(unit_label)
        self.layout_box.addLayout(row)
        self.rows[key] = (val, unit_label)

    def add_bar(self, key, label):
        name = QLabel(label.upper())
        name.setStyleSheet("color:#6e94a7;font-size:8px;font-weight:800;")
        self.layout_box.addWidget(name)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setFixedHeight(5)
        bar.setStyleSheet("""
            QProgressBar{background:#102b3a;border:0;border-radius:2px;}
            QProgressBar::chunk{background:#48dff2;border-radius:2px;}
        """)
        self.layout_box.addWidget(bar)
        self.bars[key] = bar

    def set_value(self, key, value, unit=None, color="#d9f7ff"):
        if key not in self.rows:
            return
        label, unit_label = self.rows[key]
        label.setText(str(value))
        label.setStyleSheet(f"color:{color};font-size:10px;font-weight:900;")
        if unit is not None:
            unit_label.setText(unit)

    def set_bar(self, key, value):
        if key in self.bars:
            self.bars[key].setValue(max(0, min(100, int(value))))


class HudTelemetryFooter(QFrame):
    """Reusable horizontal strip of concise telemetry fields."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame{background:#071722;border:1px solid #164052;border-radius:4px;}"
        )
        self._values = {}
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 6, 10, 6)
        self._layout.setSpacing(18)

    def add_field(self, key, label, value="--"):
        box = QVBoxLayout()
        title = QLabel(label.upper())
        title.setStyleSheet("color:#5f91a4;font-size:7px;font-weight:800;")
        val = QLabel(str(value))
        val.setStyleSheet("color:#c9f4fb;font-size:10px;font-weight:900;")
        box.addWidget(title)
        box.addWidget(val)
        self._layout.addLayout(box)
        self._values[key] = val

    def set_value(self, key, value):
        if key in self._values:
            self._values[key].setText(str(value))


class HudDataReceptionView(QWidget):
    """Animated telemetry packet receiver with measured update rate."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._packet_count = 0
        self._rate_hz = 0.0
        self._clock = QElapsedTimer()
        self._last_packet_ms = None
        self.setMinimumHeight(102)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(33)

    def register_packet(self):
        """Register one fresh simulator telemetry snapshot."""
        now = self._clock.elapsed() if self._clock.isValid() else 0
        if not self._clock.isValid():
            self._clock.start()
            now = 0
        if self._last_packet_ms is not None:
            interval = now - self._last_packet_ms
            if interval > 0:
                measured = 1000.0 / interval
                self._rate_hz = (
                    measured
                    if self._rate_hz <= 0
                    else (self._rate_hz * 0.78 + measured * 0.22)
                )
        self._last_packet_ms = now
        self._packet_count += 1
        self.update()

    def _animate(self):
        self._phase = (self._phase + 0.055) % 1.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(4, 17, 27, 225))

        # Receiver channel frame and subtle technical grid.
        p.setPen(QPen(QColor("#17485b"), 1))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 5, 5)
        p.setPen(QPen(QColor(39, 112, 139, 35), 1, Qt.PenStyle.DotLine))
        for x in range(12, max(13, w - 8), 16):
            p.drawLine(x, 28, x, 70)

        p.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
        p.setPen(QColor("#6e9eaf"))
        p.drawText(
            QRectF(10, 7, w - 20, 13), Qt.AlignmentFlag.AlignLeft, "INCOMING TELEMETRY"
        )
        p.setPen(QColor("#42f0c8"))
        p.drawText(
            QRectF(10, 20, w - 20, 12),
            Qt.AlignmentFlag.AlignLeft,
            "PACKET STREAM  /  RX",
        )

        # Three independent data lanes; packets travel toward the receiver node.
        lane_y = (42, 55, 68)
        lane_colors = (QColor("#4cebd0"), QColor("#4dcfff"), QColor("#8aabff"))
        for lane, y in enumerate(lane_y):
            p.setPen(QPen(QColor(45, 112, 132, 100), 1, Qt.PenStyle.DashLine))
            p.drawLine(12, y, w - 23, y)
            for packet in range(3):
                travel = (self._phase + packet * 0.34 + lane * 0.12) % 1.0
                x = 13 + travel * max(1, w - 43)
                color = lane_colors[lane]
                alpha = 90 + int(165 * (1.0 - travel))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(color.red(), color.green(), color.blue(), alpha))
                p.drawRoundedRect(QRectF(x, y - 3, 7, 6), 2, 2)

        # Receiver endpoint pulses as packets arrive.
        pulse = 0.5 + 0.5 * math.sin(self._phase * math.pi * 2.0)
        node_x = w - 15
        p.setPen(QPen(QColor(66, 240, 200, 100), 1))
        p.setBrush(QColor(66, 240, 200, int(25 + 55 * pulse)))
        p.drawEllipse(QPointF(node_x, 55), 9 + pulse * 2, 9 + pulse * 2)
        p.setBrush(QColor("#42f0c8"))
        p.drawEllipse(QPointF(node_x, 55), 3, 3)

        p.setPen(QPen(QColor("#17485b"), 1))
        p.drawLine(9, 80, w - 9, 80)
        p.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
        p.setPen(QColor("#638b9b"))
        p.drawText(QRectF(10, 84, 30, 12), Qt.AlignmentFlag.AlignLeft, "RX")
        p.setPen(QColor("#d7f8ff"))
        p.drawText(
            QRectF(31, 84, 66, 12),
            Qt.AlignmentFlag.AlignLeft,
            f"{self._packet_count:06d}",
        )
        p.setPen(QColor("#638b9b"))
        p.drawText(
            QRectF(max(100, w - 105), 84, 38, 12), Qt.AlignmentFlag.AlignRight, "RATE"
        )
        p.setPen(QColor("#42f0c8"))
        p.drawText(
            QRectF(max(139, w - 65), 84, 55, 12),
            Qt.AlignmentFlag.AlignRight,
            f"{self._rate_hz:4.1f} Hz",
        )
        p.end()


class HudCommunicationIndicator(QWidget):
    """Layered communication panel with link state and animated packet reception."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active = True
        self.setMinimumHeight(168)
        self.setStyleSheet("""
            QWidget#HudCommunicationPanel {
                background:rgba(4,18,29,238);
                border:1px solid #1a586b;
                border-radius:6px;
            }
            QLabel { background:transparent; }
        """)
        self.setObjectName("HudCommunicationPanel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 7, 8, 8)
        layout.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(6)
        self.link_led = QLabel("●")
        self.link_led.setStyleSheet("color:#42f0c8;font-size:13px;font-weight:900;")
        top.addWidget(self.link_led)
        title = QLabel("DATA LINK")
        title.setStyleSheet(
            "color:#d7f8ff;font-size:9px;font-weight:900;letter-spacing:1.5px;"
        )
        top.addWidget(title)
        top.addStretch()
        self.state_label = QLabel("ONLINE")
        self.state_label.setStyleSheet(
            "color:#42f0c8;font-size:8px;font-weight:900;letter-spacing:1px;"
        )
        top.addWidget(self.state_label)
        layout.addLayout(top)

        self.detail_label = QLabel("SIMULATOR TELEMETRY CHANNEL")
        self.detail_label.setStyleSheet(
            "color:#668fa0;font-size:7px;font-weight:800;letter-spacing:.6px;"
        )
        layout.addWidget(self.detail_label)

        self.receiver = HudDataReceptionView()
        layout.addWidget(self.receiver)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(1, 0, 1, 0)
        self.protocol_label = QLabel("SOURCE  /  FLIGHT SIM")
        self.protocol_label.setStyleSheet(
            "color:#638b9b;font-size:7px;font-weight:800;"
        )
        bottom.addWidget(self.protocol_label)
        bottom.addStretch()
        self.flow_label = QLabel("STREAMING")
        self.flow_label.setStyleSheet(
            "color:#42f0c8;font-size:7px;font-weight:900;letter-spacing:.8px;"
        )
        bottom.addWidget(self.flow_label)
        layout.addLayout(bottom)

    def set_link_state(self, active=True):
        self._active = bool(active)
        if self._active:
            self.receiver.register_packet()
        color = "#42f0c8" if self._active else "#f0b45d"
        self.link_led.setStyleSheet(f"color:{color};font-size:13px;font-weight:900;")
        self.state_label.setText("ONLINE" if self._active else "STANDBY")
        self.state_label.setStyleSheet(
            f"color:{color};font-size:8px;font-weight:900;letter-spacing:1px;"
        )
        self.flow_label.setText("STREAMING" if self._active else "NO DATA")
        self.flow_label.setStyleSheet(
            f"color:{color};font-size:7px;font-weight:900;letter-spacing:.8px;"
        )
        self.receiver.setVisible(self._active)
        self.detail_label.setText(
            "SIMULATOR TELEMETRY CHANNEL" if self._active else "WAITING FOR TELEMETRY"
        )


class HudSignalGraph(QWidget):
    """Scrolling telemetry oscilloscope driven by real flight-state samples."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from collections import deque

        self._samples = deque(maxlen=150)
        self._phase = 0.0
        self.setMinimumHeight(142)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(50)

    def add_sample(self, altitude, vertical_speed, ground_speed):
        self._samples.append(
            (float(altitude), float(vertical_speed), float(ground_speed))
        )
        self.update()

    def _animate(self):
        self._phase = (self._phase + 1.8) % 1000.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#04121d"))
        p.setPen(QPen(QColor("#17485b"), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 5, 5)
        p.setFont(QFont("DejaVu Sans Mono", 8, QFont.Weight.Bold))
        p.setPen(QColor("#d7f8ff"))
        p.drawText(
            QRectF(10, 7, w - 20, 14),
            Qt.AlignmentFlag.AlignLeft,
            "FLIGHT TELEMETRY / LIVE TRACE",
        )
        p.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
        x = 10
        for label, color in (
            ("ALTITUDE", QColor("#49e6d0")),
            ("VERT SPEED", QColor("#55cfff")),
            ("GROUND SPEED", QColor("#a89bff")),
        ):
            p.setPen(color)
            p.drawText(QRectF(x, 24, 95, 12), Qt.AlignmentFlag.AlignLeft, label)
            x += 105
        left, right, top, bottom = 10.0, max(11.0, w - 10.0), 43.0, h - 12.0
        plot_h = max(1.0, bottom - top)
        p.setPen(QPen(QColor(45, 103, 125, 90), 1, Qt.PenStyle.DotLine))
        for i in range(5):
            y = top + plot_h * i / 4.0
            p.drawLine(QPointF(left, y), QPointF(right, y))
        for i in range(11):
            x = left + (right - left) * i / 10.0
            p.drawLine(QPointF(x, top), QPointF(x, bottom))
        if len(self._samples) >= 2:
            channels = (
                (0, 20.0, QColor("#49e6d0")),
                (1, 3.0, QColor("#55cfff")),
                (2, 15.0, QColor("#a89bff")),
            )
            count = len(self._samples)
            for index, scale, color in channels:
                points = QPolygonF()
                for sample_index, sample in enumerate(self._samples):
                    value = max(-scale, min(scale, sample[index]))
                    normalized = (
                        max(0.0, min(1.0, value / scale))
                        if index != 1
                        else (value + scale) / (2.0 * scale)
                    )
                    px = left + (right - left) * sample_index / max(1, count - 1)
                    py = bottom - normalized * plot_h
                    points.append(QPointF(px, py))
                p.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 45), 5))
                p.drawPolyline(points)
                p.setPen(QPen(color, 1.5))
                p.drawPolyline(points)
        else:
            p.setPen(QColor("#638b9b"))
            p.setFont(QFont("DejaVu Sans Mono", 8))
            p.drawText(
                QRectF(left, top + 8, right - left, 18),
                Qt.AlignmentFlag.AlignCenter,
                "ACQUIRING TELEMETRY SAMPLES",
            )
        cursor_x = left + ((self._phase % 100.0) / 100.0) * (right - left)
        p.setPen(QPen(QColor(66, 240, 200, 100), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(cursor_x, top), QPointF(cursor_x, bottom))
        p.end()


class HudVoiceCommandPanel(QWidget):
    """High-contrast aviation HUD for synthetic voice-signal preview and future audio input."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._listening = False
        self._audio_level = 0.0
        self._wave_history = [0.0] * 144
        self._recognized_text = "DEMO PREVIEW  /  NO COMMAND"
        self._status = "SYNTHETIC DEMO"
        self._demo_level = 0.48
        self.setMinimumHeight(178)
        self.setStyleSheet("background:transparent;")
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(30)

    def set_listening(self, active):
        self._listening = bool(active)
        self._status = "LIVE AUDIO INPUT" if self._listening else "SYNTHETIC DEMO"
        if not self._listening:
            self._audio_level = 0.0
            self._recognized_text = "DEMO PREVIEW  /  NO COMMAND"
        self.update()

    def set_audio_level(self, level):
        """Accept normalized microphone amplitude from a future audio input adapter."""
        self._audio_level = max(0.0, min(1.0, float(level)))
        self.update()

    def set_recognized_text(self, text, status="COMMAND RECEIVED"):
        self._recognized_text = str(text or "NO SPEECH DETECTED")
        self._status = str(status).upper()
        self.update()

    def _animate(self):
        self._phase = (self._phase + 0.105) % (math.pi * 2.0)
        # Deterministic synthetic voice-like signal for visual demonstration only.
        t = self._phase
        envelope = 0.22 + 0.48 * (0.5 + 0.5 * math.sin(t * 0.63 - 0.8))
        syllable = 0.30 + 0.70 * abs(math.sin(t * 1.17)) ** 1.7
        self._demo_level = max(0.06, min(0.96, envelope * syllable))
        sample = (
            math.sin(t * 8.2)
            + 0.48 * math.sin(t * 15.7 + 0.8)
            + 0.22 * math.sin(t * 27.3 + 1.4)
        ) / 1.7
        self._wave_history.append(sample * self._demo_level)
        self._wave_history = self._wave_history[-144:]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#030d17"))

        # Layered instrument frame with corner registration marks.
        p.setPen(QPen(QColor("#1a5369"), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 6, 6)
        p.setPen(QPen(QColor("#42e8d0"), 2))
        for x, sx in ((7, 1), (w - 7, -1)):
            p.drawLine(x, 7, x + sx * 13, 7)
            p.drawLine(x, 7, x, 20)

        mono = "DejaVu Sans Mono"
        p.setFont(QFont(mono, 8, QFont.Weight.Bold))
        p.setPen(QColor("#d9f8ff"))
        p.drawText(
            QRectF(13, 8, max(80, w - 26), 14),
            Qt.AlignmentFlag.AlignLeft,
            "AEROS  /  VOICE INTERCEPT",
        )

        # Explicit demo/live source badge.
        live = self._listening
        accent = QColor("#49e6d0") if live else QColor("#52c9ff")
        badge_text = "LIVE INPUT" if live else "SYNTHETIC DEMO"
        badge_w = 83 if live else 105
        badge_x = max(14, w - badge_w - 12)
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 125), 1))
        p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 22))
        p.drawRoundedRect(QRectF(badge_x, 27, badge_w, 17), 3, 3)
        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(accent)
        p.drawText(
            QRectF(badge_x + 3, 29, badge_w - 6, 12),
            Qt.AlignmentFlag.AlignCenter,
            badge_text,
        )

        # Signal level and microphone receiver glyph.
        cx, cy = 29.0, 59.0
        pulse = 0.5 + 0.5 * math.sin(self._phase * 1.4)
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 45), 1))
        p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 12))
        p.drawEllipse(QPointF(cx, cy), 21 + pulse * 3, 21 + pulse * 3)
        p.setPen(QPen(accent, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(cx - 5, cy - 13, 10, 19), 5, 5)
        p.drawArc(QRectF(cx - 10, cy - 5, 20, 20), 180 * 16, 180 * 16)
        p.drawLine(QPointF(cx, cy + 15), QPointF(cx, cy + 20))
        p.drawLine(QPointF(cx - 6, cy + 20), QPointF(cx + 6, cy + 20))

        level = self._audio_level if live else self._demo_level
        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(QColor("#668fa0"))
        p.drawText(QRectF(59, 48, 95, 11), Qt.AlignmentFlag.AlignLeft, "INPUT LEVEL")
        p.setFont(QFont(mono, 11, QFont.Weight.Bold))
        p.setPen(accent)
        p.drawText(
            QRectF(59, 59, 82, 17), Qt.AlignmentFlag.AlignLeft, f"{level * 100:05.1f}%"
        )
        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(QColor("#6c91a1"))
        p.drawText(
            QRectF(145, 63, max(45, w - 158), 11),
            Qt.AlignmentFlag.AlignLeft,
            "VOICE ACTIVITY" if live else "DEMO SIGNAL ACTIVE",
        )

        # Segmented input meter.
        meter_x, meter_y = 59.0, 80.0
        meter_w = max(60.0, w - 73.0)
        segments = 34
        gap = 2.0
        seg_w = max(1.0, (meter_w - gap * (segments - 1)) / segments)
        lit = int(level * segments)
        for i in range(segments):
            x = meter_x + i * (seg_w + gap)
            color = accent if i < lit else QColor("#173342")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(x, meter_y, seg_w, 5), 1, 1)

        # Oscilloscope window and moving synthetic waveform.
        plot_top, plot_bottom = 96.0, max(128.0, h - 42.0)
        plot_left, plot_right = 12.0, max(13.0, w - 12.0)
        plot_height = plot_bottom - plot_top
        p.setPen(QPen(QColor("#17465a"), 1))
        p.setBrush(QColor(3, 19, 30, 220))
        p.drawRoundedRect(
            QRectF(plot_left, plot_top, plot_right - plot_left, plot_height), 3, 3
        )
        p.setPen(QPen(QColor(44, 115, 139, 65), 1, Qt.PenStyle.DotLine))
        for i in range(1, 4):
            y = plot_top + plot_height * i / 4.0
            p.drawLine(QPointF(plot_left + 2, y), QPointF(plot_right - 2, y))
        mid = (plot_top + plot_bottom) * 0.5
        p.setPen(QPen(QColor("#286176"), 1))
        p.drawLine(QPointF(plot_left + 2, mid), QPointF(plot_right - 2, mid))

        wave = QPolygonF()
        history = self._wave_history
        for i, value in enumerate(history):
            x = (
                plot_left
                + 3
                + (plot_right - plot_left - 6) * i / max(1, len(history) - 1)
            )
            y = mid - value * (plot_height * 0.43)
            wave.append(QPointF(x, y))
        glow = QColor(accent.red(), accent.green(), accent.blue(), 48)
        p.setPen(QPen(glow, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPolyline(wave)
        p.setPen(QPen(accent, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPolyline(wave)

        # Compact frequency spectrum at the right edge of the instrument.
        spectrum_count = 13
        spectrum_w = min(72.0, max(44.0, (w - 150.0) * 0.28))
        spectrum_x = max(plot_left + 8, plot_right - spectrum_w - 7)
        spectrum_base = plot_bottom - 5
        for i in range(spectrum_count):
            strength = (
                0.16 + 0.84 * abs(math.sin(self._phase * (1.1 + i * 0.025) + i * 0.71))
            ) * level
            bar_h = 3 + strength * max(8.0, plot_height * 0.72)
            bx = spectrum_x + i * (spectrum_w / spectrum_count)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(
                QColor(
                    accent.red(),
                    accent.green(),
                    accent.blue(),
                    85 + int(120 * strength),
                )
            )
            p.drawRoundedRect(QRectF(bx, spectrum_base - bar_h, 3.0, bar_h), 1, 1)

        # Command interpretation strip; demo text is clearly marked as an example.
        footer_y = h - 29
        p.setPen(QPen(QColor("#17465a"), 1))
        p.drawLine(10, footer_y - 4, w - 10, footer_y - 4)
        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(QColor("#6b91a1"))
        p.drawText(
            QRectF(12, footer_y, 76, 12), Qt.AlignmentFlag.AlignLeft, "COMMAND BUFFER"
        )
        p.setFont(QFont(mono, 7, QFont.Weight.Bold))
        p.setPen(QColor("#d8f7ff"))
        display_text = self._recognized_text
        if len(display_text) > 36:
            display_text = display_text[:33] + "..."
        p.drawText(
            QRectF(91, footer_y, max(20, w - 103), 12),
            Qt.AlignmentFlag.AlignLeft,
            display_text,
        )
        p.end()


class HudMotorArray(QWidget):
    """Large animated BLDC motor cross-section with live propulsion telemetry."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rpm = [0.0] * 4
        self._thrust = [0.0] * 4
        self._angles = [0.0] * 4
        self._armed = False
        self._throttle = 0.0
        self._max_rpm = 1.0
        self._voltage = 0.0
        self._current = 0.0
        self._power = 0.0
        self._total_thrust = 0.0
        self._phase = 0.0
        self.setMinimumHeight(470)
        self.setMinimumWidth(0)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(33)

    def set_motor_state(
        self,
        motor_omega,
        armed,
        motor_thrust=None,
        electrical=None,
        throttle_percent=0.0,
        max_rotor_speed=1.0,
    ):
        """Update propulsion instruments from one simulator telemetry snapshot."""
        omega = list(motor_omega or ())[:4]
        thrust = list(motor_thrust or ())[:4]
        self._rpm = [
            abs(float(omega[i])) * 60.0 / (2.0 * math.pi) if i < len(omega) else 0.0
            for i in range(4)
        ]
        self._thrust = [
            max(0.0, float(thrust[i])) if i < len(thrust) else 0.0 for i in range(4)
        ]
        self._armed = bool(armed)
        self._throttle = max(0.0, min(100.0, float(throttle_percent)))
        self._max_rpm = max(1.0, abs(float(max_rotor_speed)) * 60.0 / (2.0 * math.pi))
        bus = electrical or {}
        self._voltage = float(bus.get("voltage_v", 0.0))
        self._current = float(bus.get("current_a", 0.0))
        self._power = float(bus.get("power_w", 0.0))
        self._total_thrust = sum(self._thrust)
        self.update()

    def _animate(self):
        for index, rpm in enumerate(self._rpm):
            self._angles[index] = (
                self._angles[index] + min(rpm / 60.0 * math.tau * 0.033, 1.05)
            ) % math.tau
        self._phase = (self._phase + 0.075) % math.tau
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#030b14"))

        mono = "DejaVu Sans Mono"
        cyan = QColor("#55f0dc") if self._armed else QColor("#8195a1")
        bright = QColor("#d8f8ff")
        muted = QColor("#6e94a5")
        dim = QColor("#173d50")
        amber = QColor("#f0a66b")
        blue = QColor("#56cce9")
        rpm_avg = sum(self._rpm) / 4.0
        ratio = max(0.0, min(1.0, rpm_avg / self._max_rpm))

        p.setPen(QPen(QColor("#1b5268"), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 5, 5)

        # Instrument header.
        p.setFont(QFont(mono, 7, QFont.Weight.Bold))
        p.setPen(QColor("#a8d5e1"))
        p.drawText(
            QRectF(10, 8, w - 20, 12),
            Qt.AlignmentFlag.AlignLeft,
            "AEROS  /  BLDC DRIVE UNIT",
        )
        p.setPen(cyan)
        p.drawText(
            QRectF(10, 22, w - 20, 11),
            Qt.AlignmentFlag.AlignLeft,
            "ARMED  /  LIVE ROTOR" if self._armed else "SAFE  /  ROTOR STANDBY",
        )
        p.setPen(QPen(dim, 1))
        p.drawLine(10, 39, w - 10, 39)

        # Compact electrical instrument row.
        metrics = (
            ("BUS V", f"{self._voltage:.1f}", "V", "#f2c47e"),
            ("CURRENT", f"{self._current:.1f}", "A", "#f2c47e"),
            ("INPUT", f"{self._power:.0f}", "W", "#75dcf2"),
            ("THRUST", f"{self._total_thrust:.2f}", "N", "#55f0dc"),
        )
        gap = 5.0
        cell_w = (w - 24.0 - gap * 3) / 4.0
        for i, (label, value, unit, color) in enumerate(metrics):
            x = 12.0 + i * (cell_w + gap)
            p.setPen(QPen(dim, 1))
            p.setBrush(QColor("#071925"))
            p.drawRoundedRect(QRectF(x, 46, cell_w, 38), 3, 3)
            p.setFont(QFont(mono, 5, QFont.Weight.Bold))
            p.setPen(muted)
            p.drawText(
                QRectF(x + 2, 51, cell_w - 4, 8), Qt.AlignmentFlag.AlignCenter, label
            )
            p.setFont(QFont(mono, 8, QFont.Weight.Bold))
            p.setPen(QColor(color))
            p.drawText(
                QRectF(x + 1, 62, cell_w - 2, 14),
                Qt.AlignmentFlag.AlignCenter,
                f"{value} {unit}",
            )

        # The motor cutaway is deliberately compact, leaving room for four live flow lanes.
        diagram_top = 101.0
        diagram_bottom = h - 165.0
        cx = w * 0.5
        cy = (diagram_top + diagram_bottom) * 0.5
        radius = max(42.0, min(w * 0.315, (diagram_bottom - diagram_top) * 0.405))
        outer = radius
        rotor_angle = sum(self._angles) / 4.0

        # Outer stator casing, mounting rim and precision index marks.
        p.setBrush(QColor("#071925"))
        p.setPen(QPen(QColor("#477487"), 2))
        p.drawEllipse(QPointF(cx, cy), outer * 0.99, outer * 0.99)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#244e61"), 1))
        p.drawEllipse(QPointF(cx, cy), outer * 0.91, outer * 0.91)
        p.setPen(QPen(QColor("#3d7185"), 1))
        for tick in range(48):
            a = tick * math.tau / 48.0
            r1 = outer * (0.91 if tick % 4 else 0.86)
            r2 = outer * 0.97
            p.drawLine(
                QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                QPointF(cx + math.cos(a) * r2, cy + math.sin(a) * r2),
            )

        # Fixed stator core: twelve teeth and clearly visible copper windings.
        for index in range(12):
            a = index * math.tau / 12.0
            ux, uy = math.cos(a), math.sin(a)
            tx, ty = -uy, ux
            inner_r, outer_r = outer * 0.57, outer * 0.79
            tooth = QPolygonF(
                [
                    QPointF(
                        cx + ux * inner_r + tx * outer * 0.075,
                        cy + uy * inner_r + ty * outer * 0.075,
                    ),
                    QPointF(
                        cx + ux * outer_r + tx * outer * 0.065,
                        cy + uy * outer_r + ty * outer * 0.065,
                    ),
                    QPointF(
                        cx + ux * outer_r - tx * outer * 0.065,
                        cy + uy * outer_r - ty * outer * 0.065,
                    ),
                    QPointF(
                        cx + ux * inner_r - tx * outer * 0.075,
                        cy + uy * inner_r - ty * outer * 0.075,
                    ),
                ]
            )
            p.setPen(QPen(QColor("#8aa7b2"), 1))
            p.setBrush(QColor("#294454"))
            p.drawPolygon(tooth)

            # Copper coil is drawn as a pair of loops around each stator tooth.
            coil_center = QPointF(cx + ux * outer * 0.735, cy + uy * outer * 0.735)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#713f2d"), max(3.0, outer * 0.045)))
            p.drawEllipse(coil_center, outer * 0.075, outer * 0.075)
            p.setPen(QPen(amber, max(1.4, outer * 0.018)))
            p.drawEllipse(coil_center, outer * 0.075, outer * 0.075)
            p.setPen(QPen(QColor("#ffd09a"), 1))
            p.drawArc(
                QRectF(
                    coil_center.x() - outer * 0.075,
                    coil_center.y() - outer * 0.075,
                    outer * 0.15,
                    outer * 0.15,
                ),
                35 * 16,
                105 * 16,
            )

        # Rotor bell and fourteen alternating permanent-magnet poles.
        p.setBrush(QColor("#0b2636"))
        p.setPen(QPen(QColor("#62d7ed"), 2))
        p.drawEllipse(QPointF(cx, cy), outer * 0.555, outer * 0.555)
        p.setPen(QPen(QColor("#3d91aa"), 1))
        p.drawEllipse(QPointF(cx, cy), outer * 0.49, outer * 0.49)
        for index in range(14):
            a = rotor_angle + index * math.tau / 14.0
            ux, uy = math.cos(a), math.sin(a)
            tx, ty = -uy, ux
            r_in, r_out = outer * 0.405, outer * 0.485
            magnet = QPolygonF(
                [
                    QPointF(
                        cx + ux * r_in + tx * outer * 0.035,
                        cy + uy * r_in + ty * outer * 0.035,
                    ),
                    QPointF(
                        cx + ux * r_out + tx * outer * 0.035,
                        cy + uy * r_out + ty * outer * 0.035,
                    ),
                    QPointF(
                        cx + ux * r_out - tx * outer * 0.035,
                        cy + uy * r_out - ty * outer * 0.035,
                    ),
                    QPointF(
                        cx + ux * r_in - tx * outer * 0.035,
                        cy + uy * r_in - ty * outer * 0.035,
                    ),
                ]
            )
            p.setPen(
                QPen(QColor("#78e5f4") if index % 2 == 0 else QColor("#397caa"), 1)
            )
            p.setBrush(QColor("#15516a") if index % 2 == 0 else QColor("#12334d"))
            p.drawPolygon(magnet)

        # Center shaft, bearing race and hub detail.
        p.setBrush(QColor("#0b1b28"))
        p.setPen(QPen(QColor("#9ccbd5"), 2))
        p.drawEllipse(QPointF(cx, cy), outer * 0.285, outer * 0.285)
        p.setPen(QPen(QColor("#4f899b"), 1))
        p.drawEllipse(QPointF(cx, cy), outer * 0.235, outer * 0.235)
        p.setBrush(QColor("#193e50"))
        p.setPen(QPen(QColor("#c0eaf0"), 1.5))
        p.drawEllipse(QPointF(cx, cy), outer * 0.145, outer * 0.145)
        p.setPen(QPen(QColor("#e1fbff"), 1))
        p.drawLine(QPointF(cx - outer * 0.10, cy), QPointF(cx + outer * 0.10, cy))
        p.drawLine(QPointF(cx, cy - outer * 0.10), QPointF(cx, cy + outer * 0.10))

        # Animated commutation sweep and tachometer arc follow measured RPM.
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(65, 222, 235, 55), 2))
        p.drawArc(
            QRectF(cx - outer * 1.075, cy - outer * 1.075, outer * 2.15, outer * 2.15),
            0,
            360 * 16,
        )
        p.setPen(
            QPen(
                cyan,
                max(2.0, outer * 0.025),
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        p.drawArc(
            QRectF(cx - outer * 1.075, cy - outer * 1.075, outer * 2.15, outer * 2.15),
            90 * 16,
            -int(300 * max(0.035, ratio) * 16),
        )
        sweep_a = self._phase
        p.setPen(QPen(QColor("#b6fbff"), 2))
        p.drawLine(
            QPointF(
                cx + math.cos(sweep_a) * outer * 0.84,
                cy + math.sin(sweep_a) * outer * 0.84,
            ),
            QPointF(
                cx + math.cos(sweep_a) * outer * 1.04,
                cy + math.sin(sweep_a) * outer * 1.04,
            ),
        )

        # Keep the rotating assembly visually clean: no text or numeric overlays.

        # RPM readout and stator/rotor key stay outside the rotating assembly.
        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(amber)
        p.drawText(
            QRectF(10, diagram_top - 2, w * 0.48, 10),
            Qt.AlignmentFlag.AlignLeft,
            "STATOR / COPPER",
        )
        p.setPen(blue)
        p.drawText(
            QRectF(w * 0.52, diagram_top - 2, w * 0.46 - 10, 10),
            Qt.AlignmentFlag.AlignRight,
            "ROTOR / MAGNET",
        )
        p.setPen(bright)
        p.setFont(QFont(mono, 7, QFont.Weight.Bold))
        p.drawText(
            QRectF(10, diagram_bottom + 2, w - 20, 12),
            Qt.AlignmentFlag.AlignCenter,
            f"AVERAGE ROTOR SPEED  {rpm_avg:,.0f} RPM",
        )

        # Four animated flow ribbons visualize each motor's independent rotation.
        flow_top = diagram_bottom + 19.0
        flow_bottom = h - 105.0
        lane_h = max(10.0, (flow_bottom - flow_top) / 4.0)
        p.setFont(QFont(mono, 5, QFont.Weight.Bold))
        for index in range(4):
            y = flow_top + index * lane_h
            active = self._rpm[index] > 20.0
            lane_color = cyan if active else QColor("#405b69")
            p.setPen(QPen(dim, 1))
            p.setBrush(QColor("#071925"))
            p.drawRoundedRect(QRectF(34, y + 1, w - 46, max(7.0, lane_h - 3)), 3, 3)
            p.setPen(muted)
            p.drawText(
                QRectF(10, y, 22, lane_h - 1),
                Qt.AlignmentFlag.AlignVCenter,
                f"M{index + 1}",
            )
            bar_x = 37.0
            bar_w = max(12.0, w - 52.0)
            segment_count = 9
            segment_gap = 3.0
            segment_w = max(
                2.0, (bar_w - segment_gap * (segment_count - 1)) / segment_count
            )
            speed_ratio = max(0.0, min(1.0, self._rpm[index] / self._max_rpm))
            for segment in range(segment_count):
                sx = bar_x + segment * (segment_w + segment_gap)
                phase = (self._angles[index] * 1.8 + segment * 0.72) % math.tau
                pulse = 0.22 + 0.78 * (0.5 + 0.5 * math.sin(phase))
                alpha = int(35 + 205 * pulse * speed_ratio) if active else 35
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(
                    QColor(
                        lane_color.red(), lane_color.green(), lane_color.blue(), alpha
                    )
                )
                p.drawRoundedRect(
                    QRectF(sx, y + 3, segment_w, max(4.0, lane_h - 7)), 2, 2
                )

        # Four live ESC channels, each with RPM and proportional output.
        strip_y = h - 82.0
        p.setPen(QPen(dim, 1))
        p.drawLine(10, strip_y - 7, w - 10, strip_y - 7)
        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(muted)
        p.drawText(
            QRectF(11, strip_y - 1, w - 22, 9),
            Qt.AlignmentFlag.AlignLeft,
            "ESC / MOTOR CHANNELS",
        )
        gap = 5.0
        channel_w = (w - 24.0 - gap * 3) / 4.0
        for index in range(4):
            x = 12.0 + index * (channel_w + gap)
            y = strip_y + 12.0
            value_ratio = max(0.0, min(1.0, self._rpm[index] / self._max_rpm))
            active = self._rpm[index] > 20.0
            color = cyan if active else QColor("#526d7a")
            p.setPen(QPen(dim, 1))
            p.setBrush(QColor("#071925"))
            p.drawRoundedRect(QRectF(x, y, channel_w, 42), 3, 3)
            p.setFont(QFont(mono, 6, QFont.Weight.Bold))
            p.setPen(muted)
            p.drawText(
                QRectF(x + 1, y + 3, channel_w - 2, 9),
                Qt.AlignmentFlag.AlignCenter,
                f"ESC {index + 1}",
            )
            p.setFont(QFont(mono, 7, QFont.Weight.Bold))
            p.setPen(color)
            p.drawText(
                QRectF(x + 1, y + 14, channel_w - 2, 11),
                Qt.AlignmentFlag.AlignCenter,
                f"{self._rpm[index] / 1000.0:.1f}k",
            )
            bx, by, bw = x + 4, y + 32, max(4.0, channel_w - 8)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#173746"))
            p.drawRoundedRect(QRectF(bx, by, bw, 4), 2, 2)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(bx, by, bw * value_ratio, 4), 2, 2)

        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(muted)
        p.drawText(
            QRectF(11, h - 12, w - 22, 9),
            Qt.AlignmentFlag.AlignLeft,
            f"THROTTLE {self._throttle:.0f}%   /   {'ARMED' if self._armed else 'SAFE'}",
        )
        p.end()
