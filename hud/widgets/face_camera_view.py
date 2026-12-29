"""Live camera capture worker and face-tracking video HUD viewport."""

import math
import time

from PySide6.QtCore import QThread, Signal, Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from hud.simulation.face_recognition import IoUFaceTracker, OpenCVFaceEngine


class CameraWorker(QThread):
    frame_ready = Signal(QImage, object, float)
    status_changed = Signal(str, str)
    failed = Signal(str)

    def __init__(self, camera_index=0, parent=None):
        super().__init__(parent)
        self.camera_index = int(camera_index)
        self._running = False

    def stop(self):
        self._running = False
        self.wait(2500)

    def run(self):
        try:
            import cv2
        except ImportError:
            self.failed.emit(
                "OpenCV is not installed. Run: python3 -m pip install -r requirements-vision.txt"
            )
            return

        self._running = True
        capture = None
        backends = []
        if hasattr(cv2, "CAP_V4L2"):
            backends.append(cv2.CAP_V4L2)
        backends.append(cv2.CAP_ANY)

        try:
            # Try the selected index first, then common Linux camera indices.
            indices = list(dict.fromkeys([self.camera_index, *range(6)]))
            for index in indices:
                for backend in backends:
                    candidate = cv2.VideoCapture(index, backend)
                    if candidate.isOpened():
                        capture = candidate
                        self.camera_index = index
                        break
                    candidate.release()
                if capture is not None:
                    break

            if capture is None:
                self.failed.emit(
                    "No camera could be opened (device indices 0-5 checked). "
                    "Check camera connection, Linux camera permissions, and whether "
                    "another application is using the camera."
                )
                return

            # Keep the preview independent from the face-recognition models.
            # A missing or incompatible YuNet/SFace model must never blank the camera.
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)
            capture.set(cv2.CAP_PROP_FPS, 30)

            engine = None
            try:
                engine = OpenCVFaceEngine()
            except Exception:
                pass

            tracker = IoUFaceTracker()
            previous = time.perf_counter()
            failed_reads = 0
            inference_error_reported = False

            if engine is None:
                self.status_changed.emit(
                    "CAMERA ONLINE",
                    f"DEVICE {self.camera_index} / VIDEO ONLY - AI MODEL UNAVAILABLE",
                )
            else:
                self.status_changed.emit(
                    "CAMERA ONLINE", f"DEVICE {self.camera_index} / LIVE FACE ANALYSIS"
                )

            while self._running:
                ok, frame = capture.read()
                if not ok or frame is None:
                    failed_reads += 1
                    if failed_reads >= 90:
                        self.failed.emit(
                            f"Camera {self.camera_index} opened but produced no frames. "
                            "Try another camera device or close other camera applications."
                        )
                        break
                    self.msleep(20)
                    continue

                failed_reads = 0
                observations = []
                if engine is not None:
                    try:
                        observations = tracker.update(engine.process(frame))
                    except Exception as exc:
                        # Preserve live video if inference fails at runtime.
                        engine = None
                        if not inference_error_reported:
                            self.status_changed.emit(
                                "CAMERA ONLINE",
                                f"VIDEO ONLY / AI INFERENCE ERROR: {exc}",
                            )
                            inference_error_reported = True

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                height, width, channels = rgb.shape
                image = QImage(
                    rgb.data,
                    width,
                    height,
                    channels * width,
                    QImage.Format.Format_RGB888,
                ).copy()

                now = time.perf_counter()
                fps = 1.0 / max(1e-6, now - previous)
                previous = now
                self.frame_ready.emit(image, observations, fps)
                self.msleep(1)

        except Exception as exc:
            self.failed.emit(f"Camera pipeline error: {exc}")
        finally:
            if capture is not None:
                capture.release()
            self._running = False


class FaceCameraView(QWidget):
    """Actual camera image with clickable face-track selection overlays."""

    track_selected = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(520, 390)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.image = QImage()
        self.observations = []
        self.scan_enabled = True
        self.landmarks_enabled = True
        self.status = "WAITING FOR CAMERA"
        self.fps = 0.0
        self.scan_phase = 0
        self.selected_track_id = None
        self._image_rect = QRectF()
        self._image_scale = 1.0

    def set_frame(self, image, observations, fps):
        self.image = image
        self.observations = observations
        self.fps = float(fps)
        self.scan_phase = (self.scan_phase + 7) % max(1, self.height())
        self.update()

    def set_status(self, status):
        self.status = status
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor("#040b12"))
        outer = self.rect().adjusted(12, 12, -12, -12)
        painter.setPen(QPen(QColor("#183746"), 1))
        painter.drawRect(outer)

        if self.image.isNull():
            painter.setPen(QColor("#70e8e8"))
            painter.setFont(QFont("DejaVu Sans Mono", 11, QFont.Weight.Bold))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "CAMERA STANDBY\n\nCONNECT CAMERA TO BEGIN LIVE FACE ANALYSIS",
            )
            self._corners(
                painter, QRectF(18, 18, self.width() - 36, self.height() - 36)
            )
            painter.end()
            return

        target = QRectF(self.rect())
        image_size = self.image.size()
        scale = min(
            target.width() / image_size.width(), target.height() / image_size.height()
        )
        draw_w, draw_h = image_size.width() * scale, image_size.height() * scale
        image_rect = QRectF(
            (self.width() - draw_w) / 2, (self.height() - draw_h) / 2, draw_w, draw_h
        )
        self._image_rect = image_rect
        self._image_scale = scale
        painter.drawImage(image_rect, self.image)
        self._corners(painter, image_rect.adjusted(5, 5, -5, -5))

        for observation in self.observations:
            x, y, w, h = observation["bbox"]
            box = QRectF(
                image_rect.left() + x * scale,
                image_rect.top() + y * scale,
                w * scale,
                h * scale,
            )
            is_selected = observation.get("track_id") == self.selected_track_id
            is_registered = bool(observation.get("identity"))
            color = (
                QColor("#ffffff")
                if is_selected
                else QColor("#58f0df")
                if is_registered
                else QColor("#ffbf69")
            )

            # Preserve the original tracking frame geometry and corner treatment.
            self._corners(painter, box, color, 25 if is_selected else 17)
            painter.setPen(
                QPen(
                    QColor(
                        color.red(),
                        color.green(),
                        color.blue(),
                        220 if is_selected else 105,
                    ),
                    2 if is_selected else 1,
                )
            )
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(box.adjusted(5, 5, -5, -5), 3, 3)

            # The telemetry rail always matches the tracking frame width.
            # Only suppress MATCH telemetry when the face frame is genuinely too narrow.
            label = (
                str(observation.get("label", "UNKNOWN")).strip().upper() or "UNKNOWN"
            )
            state = "VERIFIED" if is_registered else "UNVERIFIED"
            score = observation.get("similarity")
            detection = float(observation.get("detection", 0.0) or 0.0)
            metric = float(score) if score is not None else detection
            metric = max(0.0, min(1.0, metric))

            rail_width = max(1.0, box.width())
            compact = rail_width < 190.0
            rail_height = 29.0 if compact else 54.0
            rail_x = box.left()
            rail_y = box.top() - rail_height - 9.0
            if rail_y < image_rect.top() + 4.0:
                rail_y = min(
                    image_rect.bottom() - rail_height - 4.0,
                    box.bottom() + 8.0,
                )

            # A short connector remains centered on the tracking frame.
            anchor_x = box.center().x()
            if rail_y < box.top():
                line_start = QPointF(anchor_x, rail_y + rail_height)
                line_end = QPointF(anchor_x, box.top() - 2.0)
            else:
                line_start = QPointF(anchor_x, rail_y)
                line_end = QPointF(anchor_x, box.bottom() + 2.0)
            painter.setPen(
                QPen(QColor(color.red(), color.green(), color.blue(), 145), 1)
            )
            painter.drawLine(line_start, line_end)
            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(line_end, 2.0, 2.0)

            field = QRectF(rail_x, rail_y, rail_width, rail_height)
            # Translucent HUD-glass panel: preserve the camera image beneath it.
            glass = QLinearGradient(field.topLeft(), field.bottomLeft())
            glass.setColorAt(0.0, QColor(24, 66, 76, 92))
            glass.setColorAt(0.55, QColor(10, 37, 48, 68))
            glass.setColorAt(1.0, QColor(5, 23, 34, 54))
            painter.fillRect(field, glass)
            edge = QColor(color.red(), color.green(), color.blue(), 118)
            painter.setPen(QPen(edge, 1))
            painter.drawLine(field.topLeft(), field.topRight())
            painter.drawLine(field.bottomLeft(), field.bottomRight())
            painter.drawLine(field.topLeft(), field.bottomLeft())
            painter.drawLine(field.topRight(), field.bottomRight())
            painter.setPen(QPen(QColor(190, 245, 245, 42), 1))
            painter.drawLine(
                QPointF(field.left() + 3, field.top() + 2),
                QPointF(field.right() - 3, field.top() + 2),
            )

            if compact:
                # Minimal mode only: identity and verification state.
                inner = field.adjusted(4, 1, -4, -1)
                status_width = min(72.0, max(48.0, inner.width() * 0.42))
                name_rect = QRectF(
                    inner.left(),
                    inner.top(),
                    max(1.0, inner.width() - status_width - 12.0),
                    inner.height(),
                )
                status_rect = QRectF(
                    inner.right() - status_width,
                    inner.top(),
                    status_width,
                    inner.height(),
                )
                painter.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
                painter.setPen(color)
                name_metrics = painter.fontMetrics()
                painter.drawText(
                    name_rect,
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    name_metrics.elidedText(
                        label, Qt.TextElideMode.ElideRight, int(name_rect.width())
                    ),
                )
                if is_registered:
                    # VERIFIED is represented by a compact biometric check icon.
                    center = status_rect.center()
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(QColor("#58f0df"), 2.0))
                    painter.setBrush(QColor(30, 190, 174, 48))
                    painter.drawEllipse(center, 9.0, 9.0)
                    painter.setPen(QPen(QColor("#b7fff5"), 1.0))
                    painter.drawEllipse(center, 6.8, 6.8)
                    painter.setPen(
                        QPen(
                            QColor("#8ffff0"),
                            2.6,
                            Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin,
                        )
                    )
                    painter.drawLine(
                        QPointF(center.x() - 4.0, center.y()),
                        QPointF(center.x() - 1.0, center.y() + 3.2),
                    )
                    painter.drawLine(
                        QPointF(center.x() - 1.0, center.y() + 3.2),
                        QPointF(center.x() + 4.8, center.y() - 3.8),
                    )
                else:
                    painter.setPen(QColor("#c5d7dc"))
                    status_metrics = painter.fontMetrics()
                    painter.drawText(
                        status_rect,
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                        status_metrics.elidedText(
                            state, Qt.TextElideMode.ElideRight, int(status_rect.width())
                        ),
                    )
            else:
                # Full telemetry: identity on the left, precision match reticle on the right.
                painter.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
                painter.setPen(QColor("#91aeb9"))
                painter.drawText(
                    QRectF(rail_x + 8, rail_y + 3, rail_width - 58, 11),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    (
                        f"REG {int(observation.get('identity')):04d}"
                        if is_registered
                        else f"TRACK {int(observation.get('track_id', 0)):03d}"
                    ),
                )

                gauge_size = 36.0
                gauge_x = rail_x + rail_width - gauge_size - 7.0
                gauge_y = rail_y + 6.0
                gauge_rect = QRectF(gauge_x, gauge_y, gauge_size, gauge_size)
                gauge_center = gauge_rect.center()

                # Segmented 270-degree biometric confidence reticle.
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(112, 145, 158, 85), 2.2))
                painter.drawArc(gauge_rect.adjusted(2, 2, -2, -2), 225 * 16, -270 * 16)

                segment_count = 18
                active_segments = int(round(metric * segment_count))
                for segment in range(segment_count):
                    start_angle = (225 - segment * (270 / segment_count)) * 16
                    span_angle = -(270 / segment_count - 4.0) * 16
                    segment_pen = QPen(
                        color
                        if segment < active_segments
                        else QColor(91, 119, 132, 75),
                        2.5,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.FlatCap,
                    )
                    painter.setPen(segment_pen)
                    painter.drawArc(
                        gauge_rect.adjusted(2, 2, -2, -2),
                        int(start_angle),
                        int(span_angle),
                    )

                # Fine outer index marks reinforce the optical-instrument aesthetic.
                painter.setPen(
                    QPen(QColor(color.red(), color.green(), color.blue(), 125), 1)
                )
                for tick in range(7):
                    angle = (225 - tick * 45) * 3.141592653589793 / 180.0
                    inner_r, outer_r = 18.5, 21.0
                    p1 = QPointF(
                        gauge_center.x() + inner_r * math.cos(angle),
                        gauge_center.y() - inner_r * math.sin(angle),
                    )
                    p2 = QPointF(
                        gauge_center.x() + outer_r * math.cos(angle),
                        gauge_center.y() - outer_r * math.sin(angle),
                    )
                    painter.drawLine(p1, p2)

                painter.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
                painter.setPen(color)
                painter.drawText(
                    gauge_rect.adjusted(-1, 0, 1, 0),
                    Qt.AlignmentFlag.AlignCenter,
                    f"{metric * 100:.0f}",
                )

                identity_rect = QRectF(
                    rail_x + 8, rail_y + 17, max(1.0, rail_width - 72), 17
                )
                painter.setFont(QFont("DejaVu Sans", 10, QFont.Weight.Bold))
                painter.setPen(color)
                identity_metrics = painter.fontMetrics()
                painter.drawText(
                    identity_rect,
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    identity_metrics.elidedText(
                        label, Qt.TextElideMode.ElideRight, int(identity_rect.width())
                    ),
                )
                status_rect = QRectF(
                    rail_x + 8, rail_y + 36, max(1.0, rail_width - 72), 15
                )
                if is_registered:
                    center = QPointF(
                        status_rect.left() + 10.0, status_rect.center().y()
                    )
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(QColor("#58f0df"), 2.0))
                    painter.setBrush(QColor(30, 190, 174, 48))
                    painter.drawEllipse(center, 7.0, 7.0)
                    painter.setPen(QPen(QColor("#b7fff5"), 1.0))
                    painter.drawEllipse(center, 5.2, 5.2)
                    painter.setPen(
                        QPen(
                            QColor("#8ffff0"),
                            2.2,
                            Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin,
                        )
                    )
                    painter.drawLine(
                        QPointF(center.x() - 3.0, center.y()),
                        QPointF(center.x() - 0.7, center.y() + 2.5),
                    )
                    painter.drawLine(
                        QPointF(center.x() - 0.7, center.y() + 2.5),
                        QPointF(center.x() + 3.8, center.y() - 3.0),
                    )
                else:
                    painter.setFont(QFont("DejaVu Sans Mono", 6, QFont.Weight.Bold))
                    painter.setPen(QColor("#c5d7dc"))
                    status_metrics = painter.fontMetrics()
                    painter.drawText(
                        status_rect,
                        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                        status_metrics.elidedText(
                            state, Qt.TextElideMode.ElideRight, int(status_rect.width())
                        ),
                    )

            if self.landmarks_enabled:
                painter.setPen(Qt.PenStyle.NoPen)
                for point_x, point_y in observation.get("landmarks", []):
                    landmark_point = QPointF(
                        image_rect.left() + point_x * scale,
                        image_rect.top() + point_y * scale,
                    )
                    painter.setBrush(QColor(92, 240, 229, 65))
                    painter.drawEllipse(landmark_point, 6.0, 6.0)
                    painter.setBrush(QColor("#75fff0"))
                    painter.drawEllipse(landmark_point, 2.7, 2.7)

        if self.scan_enabled:
            y = image_rect.top() + (self.scan_phase % max(1, int(image_rect.height())))
            painter.fillRect(
                QRectF(image_rect.left(), y - 1, image_rect.width(), 2),
                QColor(85, 235, 223, 48),
            )

        hud = QRectF(20, 20, 220, 29)
        painter.fillRect(hud, QColor(3, 14, 22, 210))
        painter.setPen(QColor("#78f0e8"))
        painter.setFont(QFont("DejaVu Sans Mono", 8, QFont.Weight.Bold))
        painter.drawText(
            hud.adjusted(8, 0, -4, 0),
            Qt.AlignmentFlag.AlignVCenter,
            f"LIVE OPTIC  /  {self.fps:04.1f} FPS",
        )
        footer = QRectF(20, self.height() - 48, self.width() - 40, 27)
        painter.fillRect(footer, QColor(3, 14, 22, 215))
        painter.setPen(QColor("#a8c3ce"))
        count = len(self.observations)
        painter.drawText(
            footer.adjusted(9, 0, -4, 0),
            Qt.AlignmentFlag.AlignVCenter,
            f"{self.status}    •    FACES: {count:02d}    •    LOCAL PROCESSING",
        )
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self.image.isNull():
            point = event.position()
            if self._image_rect.contains(point) and self._image_scale > 0:
                image_x = (point.x() - self._image_rect.left()) / self._image_scale
                image_y = (point.y() - self._image_rect.top()) / self._image_scale
                for observation in reversed(self.observations):
                    x, y, width, height = observation["bbox"]
                    if x <= image_x <= x + width and y <= image_y <= y + height:
                        track_id = int(observation["track_id"])
                        self.selected_track_id = track_id
                        self.track_selected.emit(track_id)
                        self.update()
                        return
                self.selected_track_id = None
                self.track_selected.emit(-1)
                self.update()
        super().mousePressEvent(event)

    @staticmethod
    def _corners(painter, rect, color=None, length=22):
        color = color or QColor("#54e9e7")
        painter.setPen(
            QPen(color, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap)
        )
        for x, sx in ((rect.left(), 1), (rect.right(), -1)):
            for y, sy in ((rect.top(), 1), (rect.bottom(), -1)):
                painter.drawLine(QPointF(x, y), QPointF(x + sx * length, y))
                painter.drawLine(QPointF(x, y), QPointF(x, y + sy * length))
