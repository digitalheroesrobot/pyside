"""Reusable face-analysis HUD components for the Vision workspace."""

from math import cos, pi, sin
from PySide6.QtCore import Qt, QPointF, QRectF, QSize
from PySide6.QtGui import (
    QColor,
    QBrush,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


CYAN = "#64e8f5"
ICE = "#d9faff"
MINT = "#54efc5"
AMBER = "#ffbf69"
RED = "#ff6478"
MUTED = "#7894a5"
PANEL = "#0b1823"


def _font(size, weight=QFont.Weight.DemiBold, family="Inter"):
    font = QFont(family)
    font.setPixelSize(size)
    font.setWeight(weight)
    return font


class HudMetric(QFrame):
    """Compact KPI tile with a clear label/value/unit hierarchy."""

    def __init__(self, label, value, unit="", accent=CYAN, parent=None):
        super().__init__(parent)
        self.setObjectName("VisionMetric")
        self.setMinimumHeight(76)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.accent = QColor(accent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 10, 13, 9)
        layout.setSpacing(3)
        self.caption = QLabel(label.upper())
        self.caption.setObjectName("VisionMetricCaption")
        self.value = QLabel(str(value))
        self.value.setObjectName("VisionMetricValue")
        self.unit = QLabel(unit)
        self.unit.setObjectName("VisionMetricUnit")
        row = QWidget()
        row_layout = QVBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(0)
        value_row = QWidget()
        value_layout = QVBoxLayout(value_row)
        value_layout.setContentsMargins(0, 0, 0, 0)
        value_layout.setSpacing(0)
        value_layout.addWidget(self.value)
        value_layout.addWidget(self.unit)
        row_layout.addWidget(value_row)
        layout.addWidget(self.caption)
        layout.addWidget(row)
        self.setStyleSheet(
            "QFrame#VisionMetric{background:#0c1a26;border:1px solid #1b3948;"
            "border-top:2px solid %s;border-radius:5px;}"
            "QLabel#VisionMetricCaption{color:#7795a7;font-size:8px;font-weight:800;"
            "letter-spacing:1.5px;background:transparent;}"
            "QLabel#VisionMetricValue{color:#e7faff;font-size:23px;font-weight:800;"
            "background:transparent;}"
            "QLabel#VisionMetricUnit{color:#6f8999;font-size:8px;font-weight:700;"
            "background:transparent;}" % accent
        )

    def set_value(self, value, unit=None):
        self.value.setText(str(value))
        if unit is not None:
            self.unit.setText(unit)


class StatusPill(QLabel):
    def __init__(self, text, color=MINT, parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            "QLabel{color:%s;background:%s;border:1px solid %s;"
            "border-radius:3px;padding:4px 8px;font-size:8px;"
            "font-weight:900;letter-spacing:1px;}"
            % (color, QColor(color).name() + "18", color)
        )


class ConfidenceBar(QWidget):
    def __init__(self, label, value=0, accent=CYAN, parent=None):
        super().__init__(parent)
        self.label_text = label
        self.value = max(0, min(100, int(value)))
        self.accent = QColor(accent)
        self.setMinimumHeight(33)

    def set_value(self, value):
        self.value = max(0, min(100, int(value)))
        self.update()

    def sizeHint(self):
        return QSize(180, 34)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        p.setFont(_font(9, QFont.Weight.Bold))
        p.setPen(QColor("#91a9b8"))
        p.drawText(0, 10, self.label_text.upper())
        p.setPen(QColor("#e8faff"))
        p.setFont(_font(10, QFont.Weight.Bold, "DejaVu Sans Mono"))
        p.drawText(w - 42, 10, f"{self.value:02d}%")
        track = QRectF(0, 19, max(10, w), 5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1c3442"))
        p.drawRoundedRect(track, 2, 2)
        fill = QRectF(0, 19, track.width() * self.value / 100, 5)
        p.setBrush(self.accent)
        p.drawRoundedRect(fill, 2, 2)
        p.setBrush(
            QColor(self.accent.red(), self.accent.green(), self.accent.blue(), 50)
        )
        p.drawEllipse(QPointF(fill.right(), 21.5), 4, 4)
        p.end()


class FaceViewport(QWidget):
    """Stylized face-analysis camera canvas with a precision tracking overlay."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(520, 390)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.t = 0.0
        self.mode = 0
        self.face_id = "F-01"
        self.identity = "SUBJECT A"
        self.confidence = 97
        self.track_state = "LOCKED"
        self.landmarks_enabled = True
        self.mesh_enabled = True
        self.show_scan = True
        self.path = []

    def set_subject(self, face_id, identity, confidence):
        self.face_id = face_id
        self.identity = identity
        self.confidence = int(confidence)
        self.update()

    def sizeHint(self):
        return QSize(900, 600)

    def _draw_face(self, p, cx, cy, scale):
        p.save()
        p.translate(cx, cy)
        p.scale(scale, scale)

        # Backdrop halo and shoulder silhouette.
        halo = QRadialGradientCompat(0, 4, 250)
        halo.setColorAt(0, QColor("#1a5260"))
        halo.setColorAt(0.58, QColor("#102c3a"))
        halo.setColorAt(1, QColor(5, 15, 24, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QRectF(-230, -250, 460, 520))

        shoulders = QPainterPath()
        shoulders.moveTo(-178, 225)
        shoulders.cubicTo(-164, 125, -95, 104, -62, 92)
        shoulders.lineTo(62, 92)
        shoulders.cubicTo(95, 104, 164, 125, 178, 225)
        shoulders.closeSubpath()
        body_grad = QLinearGradientCompat(0, 95, 0, 240, "#294858", "#0c202d")
        p.setBrush(body_grad)
        p.setPen(QPen(QColor("#497080"), 1.2))
        p.drawPath(shoulders)

        neck = QPainterPath()
        neck.moveTo(-48, 63)
        neck.lineTo(-43, 123)
        neck.quadTo(0, 158, 43, 123)
        neck.lineTo(48, 63)
        neck.closeSubpath()
        p.setBrush(QColor("#a66f58"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(neck)

        # Ears.
        p.setBrush(QColor("#b77d63"))
        p.drawEllipse(QRectF(-105, -18, 26, 57))
        p.drawEllipse(QRectF(79, -18, 26, 57))

        # Face silhouette with a soft vertical skin gradient.
        face = QPainterPath()
        face.moveTo(0, -168)
        face.cubicTo(88, -168, 108, -95, 96, -5)
        face.cubicTo(87, 79, 46, 132, 0, 140)
        face.cubicTo(-46, 132, -87, 79, -96, -5)
        face.cubicTo(-108, -95, -88, -168, 0, -168)
        skin = QLinearGradientCompat(-90, -150, 85, 125, "#d6a18a", "#8e5d4e")
        p.setBrush(skin)
        p.setPen(QPen(QColor("#e4b39a"), 1.4))
        p.drawPath(face)

        # Hair cap and temples.
        hair = QPainterPath()
        hair.moveTo(-99, -65)
        hair.cubicTo(-120, -174, -47, -205, 20, -194)
        hair.cubicTo(90, -190, 120, -139, 98, -63)
        hair.cubicTo(73, -108, 45, -123, 5, -125)
        hair.cubicTo(-35, -112, -70, -105, -99, -65)
        hair.closeSubpath()
        p.setBrush(QColor("#17242c"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(hair)

        # Eye sockets, eyebrows, eyes and nose.
        p.setPen(
            QPen(QColor("#513a35"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        p.drawLine(QPointF(-67, -49), QPointF(-23, -55))
        p.drawLine(QPointF(23, -55), QPointF(67, -49))
        p.setPen(QPen(QColor("#3d3330"), 2.2))
        p.drawArc(QRectF(-69, -42, 48, 20), 5 * 16, 170 * 16)
        p.drawArc(QRectF(21, -42, 48, 20), 5 * 16, 170 * 16)
        p.setBrush(QColor("#17252c"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(-48, -37, 8, 8))
        p.drawEllipse(QRectF(40, -37, 8, 8))
        p.setBrush(QColor("#e8c2a8"))
        p.drawEllipse(QRectF(-50, -39, 3, 3))
        p.drawEllipse(QRectF(38, -39, 3, 3))
        p.setPen(
            QPen(QColor("#855748"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        p.drawLine(QPointF(0, -24), QPointF(-5, 30))
        p.drawLine(QPointF(-5, 30), QPointF(8, 35))
        p.setPen(QPen(QColor("#70453f"), 2.4))
        p.drawArc(QRectF(-28, 62, 56, 21), 195 * 16, 150 * 16)

        # Facial feature landmarks and triangulated mesh.
        landmarks = [
            (-68, -40),
            (-55, -48),
            (-39, -50),
            (-24, -45),
            (-18, -38),
            (18, -38),
            (24, -45),
            (39, -50),
            (55, -48),
            (68, -40),
            (-60, -18),
            (-38, -14),
            (0, -12),
            (38, -14),
            (60, -18),
            (-44, 5),
            (-25, 13),
            (0, 18),
            (25, 13),
            (44, 5),
            (-28, 65),
            (-14, 72),
            (0, 75),
            (14, 72),
            (28, 65),
            (0, 105),
            (-62, 25),
            (62, 25),
            (-48, 88),
            (48, 88),
        ]
        if self.mesh_enabled:
            p.setPen(QPen(QColor(71, 231, 238, 95), 0.8))
            links = [
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 4),
                (5, 6),
                (6, 7),
                (7, 8),
                (8, 9),
                (0, 10),
                (4, 10),
                (5, 13),
                (9, 14),
                (10, 11),
                (11, 12),
                (12, 13),
                (13, 14),
                (10, 15),
                (11, 16),
                (12, 17),
                (13, 18),
                (14, 19),
                (15, 16),
                (16, 17),
                (17, 18),
                (18, 19),
                (15, 20),
                (16, 21),
                (17, 22),
                (18, 23),
                (19, 24),
                (20, 21),
                (21, 22),
                (22, 23),
                (23, 24),
                (20, 25),
                (24, 25),
                (26, 28),
                (27, 29),
            ]
            for a, b in links:
                p.drawLine(QPointF(*landmarks[a]), QPointF(*landmarks[b]))
        if self.landmarks_enabled:
            for i, (x, y) in enumerate(landmarks):
                color = (
                    QColor("#f4ffff") if i in (2, 7, 12, 17, 22) else QColor("#62f2e2")
                )
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(color)
                p.drawEllipse(
                    QPointF(x, y),
                    2.1 if i in (2, 7, 12, 17, 22) else 1.35,
                    2.1 if i in (2, 7, 12, 17, 22) else 1.35,
                )

        # Soft face contour guides.
        p.setPen(QPen(QColor(91, 239, 233, 120), 1, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(-100, -170, 200, 320), 80 * 16, 200 * 16)
        p.restore()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        rect = self.rect()
        p.fillRect(rect, QColor("#06111b"))

        # Deep camera vignette with a subtle technical grid.
        bg = QLinearGradientCompat(
            0, 0, self.width(), self.height(), "#0b202d", "#07121d"
        )
        p.fillRect(rect, bg)
        p.setPen(QPen(QColor(68, 183, 205, 18), 1))
        for x in range(0, self.width(), 36):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 36):
            p.drawLine(0, y, self.width(), y)

        # Camera framing marks.
        margin = 18
        p.setPen(QPen(QColor("#284957"), 1))
        p.drawRect(rect.adjusted(margin, margin, -margin, -margin))
        self._corner(
            p, QRectF(12, 12, self.width() - 24, self.height() - 24), QColor(CYAN), 24
        )

        # Face and acquisition frame.
        scale = min((self.width() - 150) / 460, (self.height() - 110) / 520)
        scale = max(0.55, min(scale, 1.15))
        cx = self.width() * 0.51 + sin(self.t * 0.8) * 3
        cy = self.height() * 0.49
        self._draw_face(p, cx, cy, scale)

        box_w, box_h = 250 * scale, 385 * scale
        box = QRectF(cx - box_w / 2, cy - box_h / 2 - 4, box_w, box_h)
        self._corner(p, box, QColor(CYAN), 19)
        p.setPen(QPen(QColor(77, 236, 221, 70), 1, Qt.PenStyle.DashLine))
        p.drawRoundedRect(box.adjusted(8, 8, -8, -8), 4, 4)

        # Top-left tracking label and right confidence tag.
        p.setFont(_font(9, QFont.Weight.Bold, "DejaVu Sans Mono"))
        p.setPen(QColor(MINT))
        p.drawText(34, 42, "FACE TRACK  /  " + self.face_id)
        p.setPen(QColor("#8aa7b7"))
        p.drawText(34, 59, "LANDMARK MODEL  •  68 POINTS")
        tag = QRectF(self.width() - 172, 26, 136, 29)
        p.fillRect(tag, QColor(7, 27, 37, 225))
        p.setPen(QPen(QColor(MINT), 1))
        p.drawRect(tag)
        p.setPen(QColor(MINT))
        p.drawText(
            tag.adjusted(8, 0, -5, 0),
            Qt.AlignmentFlag.AlignVCenter,
            f"LOCK  {self.confidence:02d}%",
        )

        # Corner metadata, scale ticks and center reticle.
        p.setPen(QPen(QColor("#4e8190"), 1))
        for i in range(11):
            y = 92 + i * max(14, (self.height() - 190) // 10)
            p.drawLine(self.width() - 32, y, self.width() - (42 if i % 5 else 52), y)
        p.setPen(QPen(QColor(97, 236, 242, 100), 1))
        p.drawLine(cx - 20, cy, cx - 8, cy)
        p.drawLine(cx + 8, cy, cx + 20, cy)
        p.drawLine(cx, cy - 20, cx, cy - 8)
        p.drawLine(cx, cy + 8, cx, cy + 20)

        if self.show_scan:
            y = int(80 + (self.t * 95) % max(100, self.height() - 150))
            scan = QLinearGradientCompat(0, y - 18, 0, y + 2, "#00131e", "#326c73")
            scan.setColorAt(0, QColor(48, 212, 205, 0))
            scan.setColorAt(1, QColor(48, 212, 205, 42))
            p.fillRect(QRectF(20, y - 18, self.width() - 40, 20), scan)
            p.setPen(QPen(QColor(83, 238, 222, 125), 1))
            p.drawLine(20, y, self.width() - 20, y)

        # Footer data strip.
        footer = QRectF(20, self.height() - 51, self.width() - 40, 31)
        p.fillRect(footer, QColor(3, 13, 21, 220))
        p.setPen(QColor("#91aebd"))
        p.setFont(_font(8, QFont.Weight.Bold, "DejaVu Sans Mono"))
        p.drawText(
            footer.adjusted(10, 0, 0, 0),
            Qt.AlignmentFlag.AlignVCenter,
            "SOURCE  /  SYNTHETIC CAMERA",
        )
        p.setPen(QColor(MINT))
        p.drawText(
            footer.adjusted(footer.width() * 0.43, 0, 0, 0),
            Qt.AlignmentFlag.AlignVCenter,
            "TRACK  " + self.track_state,
        )
        p.setPen(QColor("#91aebd"))
        p.drawText(
            footer.adjusted(footer.width() * 0.73, 0, -8, 0),
            Qt.AlignmentFlag.AlignVCenter,
            "30 FPS  •  DEMO",
        )
        p.end()

    @staticmethod
    def _corner(p, r, color, length):
        p.setPen(QPen(color, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap))
        for x, sx in ((r.left(), 1), (r.right(), -1)):
            for y, sy in ((r.top(), 1), (r.bottom(), -1)):
                p.drawLine(QPointF(x, y), QPointF(x + sx * length, y))
                p.drawLine(QPointF(x, y), QPointF(x, y + sy * length))


class QRadialGradientCompat:
    def __new__(cls, cx, cy, radius):
        from PySide6.QtGui import QRadialGradient

        return QRadialGradient(QPointF(cx, cy), radius)


class QLinearGradientCompat:
    def __new__(cls, x1, y1, x2, y2, start, end):
        gradient = QLinearGradientCompat._create(x1, y1, x2, y2)
        gradient.setColorAt(0, QColor(start))
        gradient.setColorAt(1, QColor(end))
        return gradient

    @staticmethod
    def _create(x1, y1, x2, y2):
        from PySide6.QtGui import QLinearGradient

        return QLinearGradient(x1, y1, x2, y2)
