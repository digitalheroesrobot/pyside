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
    """Perspective-rendered electric motor HUD driven by live simulator telemetry."""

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
        self.setMinimumHeight(390)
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
        """Update all propulsion instruments from one coherent simulator snapshot."""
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
                self._angles[index] + min(rpm / 60.0, 35.0) * 0.11
            ) % (math.pi * 2.0)
        self.update()

    def paintEvent(self, event):
        from PySide6.QtGui import QLinearGradient, QRadialGradient

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#030b14"))
        p.setPen(QPen(QColor("#17485b"), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 7, 7)

        mono = "DejaVu Sans Mono"
        accent = QColor("#4cebd0") if self._armed else QColor("#718995")
        rpm_avg = sum(self._rpm) / max(1, len(self._rpm))
        spin_ratio = max(0.0, min(1.0, rpm_avg / self._max_rpm))

        p.setFont(QFont(mono, 7, QFont.Weight.Bold))
        p.setPen(QColor("#82aebd"))
        p.drawText(
            QRectF(12, 8, w - 24, 12),
            Qt.AlignmentFlag.AlignLeft,
            "AEROS  /  BRUSHLESS DC MOTOR",
        )
        p.setPen(accent)
        p.drawText(
            QRectF(12, 22, w - 24, 12),
            Qt.AlignmentFlag.AlignLeft,
            "ROTOR ACTIVE" if self._armed else "DRIVE SAFE  /  ROTOR STANDBY",
        )
        p.setPen(QPen(QColor("#17485b"), 1))
        p.drawLine(11, 41, w - 11, 41)

        # Compact live instrument band sized for the narrow right-hand column.
        gap = 8.0
        cell_w = max(48.0, (w - 30.0 - gap) / 2.0)
        metric_y = 49.0
        metrics = (
            (12.0, "AVG ROTOR SPEED", f"{rpm_avg:,.0f}", "RPM", "#8defff"),
            (12.0 + cell_w + gap, "DC BUS POWER", f"{self._power:.1f}", "W", "#8defff"),
        )
        for x, label, value, unit, color in metrics:
            p.setFont(QFont(mono, 6, QFont.Weight.Bold))
            p.setPen(QColor("#638b9b"))
            p.drawText(
                QRectF(x, metric_y, cell_w, 9), Qt.AlignmentFlag.AlignLeft, label
            )
            p.setFont(QFont(mono, 11, QFont.Weight.Bold))
            p.setPen(QColor(color))
            p.drawText(
                QRectF(x, metric_y + 10, cell_w, 16), Qt.AlignmentFlag.AlignLeft, value
            )
            p.setFont(QFont(mono, 6, QFont.Weight.Bold))
            p.setPen(QColor("#638b9b"))
            p.drawText(
                QRectF(x, metric_y + 27, cell_w, 8), Qt.AlignmentFlag.AlignLeft, unit
            )

        # Perspective motor assembly: a cast-metal cylindrical housing viewed obliquely.
        # The rear shell is offset to create visible depth behind the front rotor bell.
        cx = w * 0.52
        cy = h * 0.49
        face_rx = min(w * 0.205, 58.0)
        face_ry = min(h * 0.105, 39.0)
        depth_x = min(w * 0.20, 54.0)
        depth_y = -face_ry * 0.72
        front = QPointF(cx + depth_x * 0.42, cy + face_ry * 0.42)
        rear = QPointF(cx - depth_x * 0.58, cy - face_ry * 0.58)

        # Soft floor shadow and a volumetric cyan backlight.
        shadow_gradient = QRadialGradient(
            QPointF(cx, cy + face_ry * 1.35), face_rx * 2.0
        )
        shadow_gradient.setColorAt(0.0, QColor(30, 174, 205, 78))
        shadow_gradient.setColorAt(1.0, QColor(3, 11, 20, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(shadow_gradient)
        p.drawEllipse(QPointF(cx, cy + face_ry * 1.25), face_rx * 2.0, face_ry * 1.55)

        # Main motor barrel, with a metallic light-to-dark gradient across its length.
        top_back = QPointF(rear.x(), rear.y() - face_ry * 0.82)
        top_front = QPointF(front.x(), front.y() - face_ry * 0.82)
        bottom_front = QPointF(front.x(), front.y() + face_ry * 0.82)
        bottom_back = QPointF(rear.x(), rear.y() + face_ry * 0.82)
        barrel = QPolygonF([top_back, top_front, bottom_front, bottom_back])
        metal = QLinearGradient(top_back, bottom_front)
        metal.setColorAt(0.0, QColor("#172b39"))
        metal.setColorAt(0.24, QColor("#8ba4ad"))
        metal.setColorAt(0.43, QColor("#304957"))
        metal.setColorAt(0.68, QColor("#101e2a"))
        metal.setColorAt(1.0, QColor("#42616e"))
        p.setPen(QPen(QColor("#8ab5c2"), 1.2))
        p.setBrush(metal)
        p.drawPolygon(barrel)

        # Rear end cap and cooling fins add a machined, layered silhouette.
        rear_gradient = QLinearGradient(
            rear.x() - face_rx, rear.y(), rear.x() + face_rx, rear.y()
        )
        rear_gradient.setColorAt(0.0, QColor("#101b26"))
        rear_gradient.setColorAt(0.5, QColor("#627d88"))
        rear_gradient.setColorAt(1.0, QColor("#172b38"))
        p.setPen(QPen(QColor("#547987"), 1.0))
        p.setBrush(rear_gradient)
        p.drawEllipse(rear, face_rx * 0.78, face_ry * 0.78)
        for fin in range(5):
            t = (fin + 1) / 6.0
            x = rear.x() + (front.x() - rear.x()) * t
            y = rear.y() + (front.y() - rear.y()) * t
            p.setPen(QPen(QColor(177, 214, 222, 75), 1.0))
            p.drawLine(
                QPointF(x - face_rx * 0.58, y - face_ry * 0.68),
                QPointF(x + face_rx * 0.58, y + face_ry * 0.68),
            )

        # Front rotor bell: layered elliptical rings simulate a 3D machined alloy face.
        bell_gradient = QRadialGradient(
            QPointF(front.x() - face_rx * 0.25, front.y() - face_ry * 0.38),
            face_rx * 1.55,
        )
        bell_gradient.setColorAt(0.0, QColor("#d1e6e8"))
        bell_gradient.setColorAt(0.20, QColor("#718d99"))
        bell_gradient.setColorAt(0.48, QColor("#263e4c"))
        bell_gradient.setColorAt(0.78, QColor("#0b1a27"))
        bell_gradient.setColorAt(1.0, QColor("#5b8996"))
        p.setPen(QPen(QColor("#b4dce2"), 1.5))
        p.setBrush(bell_gradient)
        p.drawEllipse(front, face_rx, face_ry)

        # Copper stator windings remain stationary beneath the rotating outer bell.
        p.setPen(
            QPen(
                QColor("#b66c39"),
                max(2.0, face_rx * 0.075),
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        for coil in range(12):
            a = math.radians(coil * 30.0)
            inner_x = face_rx * 0.43
            inner_y = face_ry * 0.43
            outer_x = face_rx * 0.70
            outer_y = face_ry * 0.70
            p.drawLine(
                QPointF(
                    front.x() + math.cos(a) * inner_x, front.y() + math.sin(a) * inner_y
                ),
                QPointF(
                    front.x() + math.cos(a) * outer_x, front.y() + math.sin(a) * outer_y
                ),
            )
        p.setPen(QPen(QColor("#f0ad67"), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(front, face_rx * 0.73, face_ry * 0.73)

        # Rotating rotor magnet carrier and vent slots follow measured mean motor RPM.
        p.setPen(QPen(QColor("#9adce6"), 1.3))
        p.setBrush(QColor(8, 25, 37, 225))
        p.drawEllipse(front, face_rx * 0.57, face_ry * 0.57)
        rotor_angle = sum(self._angles) / max(1, len(self._angles))
        for slot in range(10):
            a = rotor_angle + slot * math.tau / 10.0
            p.setPen(
                QPen(
                    QColor("#5ad9ee"),
                    2.0,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            p.drawLine(
                QPointF(
                    front.x() + math.cos(a) * face_rx * 0.34,
                    front.y() + math.sin(a) * face_ry * 0.34,
                ),
                QPointF(
                    front.x() + math.cos(a) * face_rx * 0.52,
                    front.y() + math.sin(a) * face_ry * 0.52,
                ),
            )

        # Central bearing, raised shaft and hexagonal propeller mount.
        bearing_gradient = QRadialGradient(
            QPointF(front.x() - face_rx * 0.06, front.y() - face_ry * 0.12),
            face_rx * 0.35,
        )
        bearing_gradient.setColorAt(0.0, QColor("#f0ffff"))
        bearing_gradient.setColorAt(0.35, QColor("#8caeb8"))
        bearing_gradient.setColorAt(1.0, QColor("#1a3544"))
        p.setPen(QPen(QColor("#c2edf1"), 1.2))
        p.setBrush(bearing_gradient)
        p.drawEllipse(front, face_rx * 0.25, face_ry * 0.25)
        p.setBrush(QColor("#183c4b"))
        p.drawEllipse(front, face_rx * 0.115, face_ry * 0.115)
        p.setPen(QPen(QColor("#d5fbff"), 1.2))
        p.drawEllipse(front, face_rx * 0.055, face_ry * 0.055)

        # A small perspective shaft projects toward the viewer at the lower-right.
        shaft_end = QPointF(front.x() + face_rx * 0.72, front.y() + face_ry * 0.58)
        p.setPen(
            QPen(
                QColor("#0a1822"),
                max(5.0, face_rx * 0.16),
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        p.drawLine(front, shaft_end)
        p.setPen(
            QPen(
                QColor("#b5dce2"),
                max(2.0, face_rx * 0.065),
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        p.drawLine(front, shaft_end)
        p.setPen(QPen(QColor("#e0faff"), 1.0))
        p.setBrush(QColor("#355969"))
        p.drawEllipse(shaft_end, max(3.0, face_rx * 0.085), max(2.5, face_ry * 0.085))

        # Rotational energy arc and a moving specular highlight.
        arc_rect = QRectF(
            front.x() - face_rx * 1.16,
            front.y() - face_ry * 1.16,
            face_rx * 2.32,
            face_ry * 2.32,
        )
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(accent, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(
            arc_rect,
            int((150 - math.degrees(rotor_angle)) * 16),
            int(-260 * max(0.06, spin_ratio) * 16),
        )
        highlight_angle = rotor_angle
        highlight = QPointF(
            front.x() + math.cos(highlight_angle) * face_rx * 0.91,
            front.y() + math.sin(highlight_angle) * face_ry * 0.91,
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#c9fbff"))
        p.drawEllipse(highlight, 2.3, 2.3)

        # Compact thrust and current readouts below the motor.
        info_y = min(h - 119.0, cy + face_ry * 1.78)
        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(QColor("#638b9b"))
        p.drawText(
            QRectF(12, info_y, w - 24, 9),
            Qt.AlignmentFlag.AlignCenter,
            "LIVE ELECTRICAL / MECHANICAL OUTPUT",
        )
        p.setFont(QFont(mono, 8, QFont.Weight.Bold))
        p.setPen(QColor("#4cebd0"))
        p.drawText(
            QRectF(12, info_y + 10, w - 24, 12),
            Qt.AlignmentFlag.AlignCenter,
            f"THRUST  {self._total_thrust:.2f} N   /   CURRENT  {self._current:.2f} A",
        )

        # Four independently measured ESC channels.
        strip_y = h - 72.0
        p.setPen(QPen(QColor("#17485b"), 1))
        p.drawLine(12, strip_y - 8, w - 12, strip_y - 8)
        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(QColor("#688f9f"))
        p.drawText(
            QRectF(12, strip_y - 1, w - 24, 9),
            Qt.AlignmentFlag.AlignLeft,
            "ESC / FOUR MOTOR CHANNELS",
        )
        cell_gap = 5.0
        cell_w = max(24.0, (w - 24.0 - cell_gap * 3) / 4.0)
        for index in range(4):
            x = 12.0 + index * (cell_w + cell_gap)
            y = strip_y + 12.0
            ratio = max(0.0, min(1.0, self._rpm[index] / self._max_rpm))
            running = self._rpm[index] > 20.0
            color = QColor("#4cebd0") if running else QColor("#526d7a")
            p.setPen(QPen(QColor("#1b4658"), 1))
            p.setBrush(QColor("#092131"))
            p.drawRoundedRect(QRectF(x, y, cell_w, 42), 3, 3)
            p.setFont(QFont(mono, 6, QFont.Weight.Bold))
            p.setPen(QColor("#84aebb"))
            p.drawText(
                QRectF(x + 3, y + 4, cell_w - 6, 9),
                Qt.AlignmentFlag.AlignCenter,
                f"M{index + 1}",
            )
            p.setFont(QFont(mono, 7, QFont.Weight.Bold))
            p.setPen(color)
            p.drawText(
                QRectF(x + 2, y + 15, cell_w - 4, 11),
                Qt.AlignmentFlag.AlignCenter,
                f"{self._rpm[index] / 1000.0:.1f}k",
            )
            bx, by, bw = x + 4, y + 32, max(4.0, cell_w - 8)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#173746"))
            p.drawRoundedRect(QRectF(bx, by, bw, 4), 2, 2)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(bx, by, bw * ratio, 4), 2, 2)

        p.setFont(QFont(mono, 6, QFont.Weight.Bold))
        p.setPen(QColor("#668e9e"))
        footer = f"BUS {self._voltage:.1f} V   /   THROTTLE {self._throttle:.0f}%   /   {'ARMED' if self._armed else 'SAFE'}"
        p.drawText(QRectF(12, h - 12, w - 24, 9), Qt.AlignmentFlag.AlignLeft, footer)
        p.end()
