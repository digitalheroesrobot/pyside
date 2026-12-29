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

            # Biometric telemetry overlay: a floating data rail, not a boxed caption.
            label = str(observation.get("label", "UNKNOWN")).strip().upper()
            track = int(observation.get("track_id", 0))
            score = observation.get("similarity")
            detection = float(observation.get("detection", 0.0) or 0.0)
            state = (
                "LOCKED"
                if is_selected
                else "IDENTIFIED"
                if is_registered
                else "UNVERIFIED"
            )
            metric = float(score) if score is not None else detection
            metric_name = "MATCH" if score is not None else "DETECT"
            metric = max(0.0, min(1.0, metric))

            rail_width = min(310.0, max(190.0, image_rect.width() - 18.0))
            rail_height = 43.0
            rail_x = min(
                max(image_rect.left() + 9.0, box.left() - 3.0),
                image_rect.right() - rail_width - 9.0,
            )
            rail_y = box.top() - rail_height - 12.0
            if rail_y < image_rect.top() + 8.0:
                rail_y = min(
                    image_rect.bottom() - rail_height - 8.0,
                    box.bottom() + 10.0,
                )

            # Fine leader line and endpoint tie the telemetry to this face.
            anchor_x = min(
                max(box.center().x(), rail_x + 12.0), rail_x + rail_width - 12.0
            )
            if rail_y < box.top():
                line_start = QPointF(anchor_x, rail_y + rail_height)
                line_end = QPointF(box.center().x(), box.top() - 3.0)
            else:
                line_start = QPointF(anchor_x, rail_y)
                line_end = QPointF(box.center().x(), box.bottom() + 3.0)
            painter.setPen(
                QPen(QColor(color.red(), color.green(), color.blue(), 155), 1)
            )
            painter.drawLine(line_start, line_end)
            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(line_end, 2.5, 2.5)

            # Translucent lower field with an open top edge gives the data a HUD feel.
            field = QRectF(rail_x, rail_y, rail_width, rail_height)
            painter.fillRect(field, QColor(2, 12, 20, 188))
            painter.setPen(
                QPen(QColor(color.red(), color.green(), color.blue(), 175), 1)
            )
            painter.drawLine(
                QPointF(rail_x, rail_y + rail_height),
                QPointF(rail_x + rail_width, rail_y + rail_height),
            )
            painter.drawLine(
                QPointF(rail_x, rail_y + 5),
                QPointF(rail_x, rail_y + rail_height),
            )
            painter.drawLine(
                QPointF(rail_x + rail_width, rail_y + 5),
                QPointF(rail_x + rail_width, rail_y + rail_height),
            )

            # Track identifier and identity occupy a clear hierarchy.
            painter.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
            painter.setPen(QColor("#91aeb9"))
            painter.drawText(
                QRectF(rail_x + 9, rail_y + 3, 70, 12),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"TRACK {track:03d}",
            )
            painter.setFont(QFont("DejaVu Sans", 10, QFont.Weight.Bold))
            painter.setPen(color)
            identity_width = max(78.0, rail_width - 119.0)
            painter.drawText(
                QRectF(rail_x + 9, rail_y + 15, identity_width, 20),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                label[:18],
            )

            # Status is a small independent state marker, not another text box.
            state_x = rail_x + 9
            state_y = rail_y + rail_height - 5
            painter.setPen(QPen(color, 1.4))
            painter.drawLine(
                QPointF(state_x, state_y),
                QPointF(state_x + 19, state_y),
            )
            painter.setFont(QFont("DejaVu Sans Mono", 6, QFont.Weight.Bold))
            painter.setPen(QColor("#c5d7dc"))
            painter.drawText(
                QRectF(state_x + 24, rail_y + 27, 105, 12),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                state,
            )

            # Compact confidence meter and live percentage at the opposite end.
            meter_x = rail_x + rail_width - 76
            meter_y = rail_y + 9
            painter.setFont(QFont("DejaVu Sans Mono", 6, QFont.Weight.Bold))
            painter.setPen(QColor("#8aa6b2"))
            painter.drawText(
                QRectF(meter_x, rail_y + 1, 66, 10),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                metric_name,
            )
            painter.setFont(QFont("DejaVu Sans Mono", 10, QFont.Weight.Bold))
            painter.setPen(color)
            painter.drawText(
                QRectF(meter_x, rail_y + 10, 66, 17),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{metric * 100:02.0f}%",
            )
            meter = QRectF(meter_x, meter_y + 27, 66, 3)
            painter.fillRect(meter, QColor(105, 132, 145, 65))
            painter.fillRect(
                QRectF(meter.x(), meter.y(), meter.width() * metric, meter.height()),
                color,
            )
            for tick in range(1, 5):
                tick_x = meter.x() + meter.width() * tick / 5.0
                painter.setPen(QPen(QColor("#06131b"), 1))
                painter.drawLine(
                    QPointF(tick_x, meter.y()),
                    QPointF(tick_x, meter.bottom()),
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
