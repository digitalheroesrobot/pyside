"""Live camera capture worker and face-tracking video HUD viewport."""

import time

from PySide6.QtCore import QThread, Signal, Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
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
            ).adjusted(-3, -3, 3, 3)
            is_selected = observation.get("track_id") == self.selected_track_id
            is_registered = bool(observation.get("identity"))
            color = (
                QColor("#8ffff4")
                if is_selected
                else QColor("#55e7d8")
                if is_registered
                else QColor("#ffbd69")
            )
            track = int(observation.get("track_id", 0))
            label = observation.get("label", "UNKNOWN")
            status = "LOCKED" if is_selected else "ID" if is_registered else "UNREG"
            corner_len = max(13, min(30, int(min(box.width(), box.height()) * 0.22)))

            if is_selected:
                # Layered target-lock glow, followed by a crisp luminous reticle.
                self._corners(
                    painter,
                    box.adjusted(-3, -3, 3, 3),
                    QColor(72, 255, 238, 45),
                    corner_len + 5,
                )
                self._corners(painter, box, color, corner_len)
                painter.setPen(QPen(QColor(100, 255, 244, 185), 1))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(box)
                cx, cy = box.center().x(), box.center().y()
                painter.setPen(QPen(QColor(125, 255, 246, 190), 1))
                painter.drawLine(QPointF(cx - 9, cy), QPointF(cx - 3, cy))
                painter.drawLine(QPointF(cx + 3, cy), QPointF(cx + 9, cy))
                painter.drawLine(QPointF(cx, cy - 9), QPointF(cx, cy - 3))
                painter.drawLine(QPointF(cx, cy + 3), QPointF(cx, cy + 9))
                painter.setBrush(QColor(125, 255, 246, 220))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QPointF(cx, cy), 1.8, 1.8)
            else:
                self._corners(painter, box, color, corner_len)

            score = observation.get("similarity")
            score_text = f"  {score * 100:.0f}%" if score is not None else ""
            title = f"TRK-{track:03d}  /  {label}{score_text}"
            tag_width = max(126, min(260, int(box.width() + 75)))
            tag_height = 23 if is_selected else 19
            tag_y = max(7, box.top() - tag_height - 5)
            tag = QRectF(box.left(), tag_y, tag_width, tag_height)
            painter.fillRect(tag, QColor(2, 12, 20, 232))
            painter.setPen(QPen(color, 1))
            painter.drawRect(tag)
            painter.setFont(
                QFont("DejaVu Sans Mono", 8 if is_selected else 7, QFont.Weight.Bold)
            )
            painter.drawText(
                tag.adjusted(7, 0, -5, 0),
                Qt.AlignmentFlag.AlignVCenter,
                f"◈ {status}  /  {title}",
            )

            if is_selected:
                # Small range ticks make the selected frame read as a targeting HUD.
                painter.setPen(QPen(QColor(113, 255, 245, 185), 1))
                for fraction in (0.25, 0.5, 0.75):
                    tx = box.left() + box.width() * fraction
                    painter.drawLine(
                        QPointF(tx, box.top() - 4), QPointF(tx, box.top() + 2)
                    )
                    painter.drawLine(
                        QPointF(tx, box.bottom() - 2), QPointF(tx, box.bottom() + 4)
                    )
                painter.drawText(
                    QRectF(box.left(), box.bottom() + 5, tag_width, 16),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    f"TRACK LOCK  /  DET {observation.get('detection', 0.0) * 100:.0f}%",
                )

            if self.landmarks_enabled:
                painter.setPen(Qt.PenStyle.NoPen)
                for point_x, point_y in observation.get("landmarks", []):
                    landmark_point = QPointF(
                        image_rect.left() + point_x * scale,
                        image_rect.top() + point_y * scale,
                    )
                    painter.setBrush(QColor(92, 240, 229, 65))
                    painter.drawEllipse(landmark_point, 5.0, 5.0)
                    painter.setBrush(color)
                    painter.drawEllipse(landmark_point, 2.2, 2.2)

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
