"""Monocular video-to-3D reconstruction using relative depth and a live point cloud."""

import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal, QUrl
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
    QWidget, QSplitter
)

try:
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    QWebEngineSettings = None
    QWebEngineView = None

PAGE_DIR = Path(__file__).resolve().parents[1]
VIEWER_HTML = PAGE_DIR / "three" / "video_to_3d.html"


class FrameMailbox:
    def __init__(self):
        self.lock = threading.Lock()
        self.frame = None
        self.sequence = 0
        self.running = True

    def publish(self, frame):
        with self.lock:
            self.frame = frame
            self.sequence += 1

    def latest(self, after_sequence=None):
        with self.lock:
            if self.frame is None or (
                after_sequence is not None and self.sequence == after_sequence
            ):
                return None, self.sequence
            return self.frame.copy(), self.sequence


class VideoSourceWorker(QThread):
    status = Signal(str)
    failed = Signal(str)

    def __init__(self, source, mailbox, parent=None):
        super().__init__(parent)
        self.source = source
        self.mailbox = mailbox
        self._running = True

    def stop(self):
        self._running = False
        self.wait(2500)

    def run(self):
        try:
            import cv2
        except ImportError:
            self.failed.emit("OpenCV is required. Install the AEROS vision dependencies.")
            return
        capture = cv2.VideoCapture(self.source)
        if not capture.isOpened():
            self.failed.emit("Could not open the selected video source.")
            return
        fps = capture.get(cv2.CAP_PROP_FPS)
        interval = 1.0 / min(30.0, max(10.0, fps if fps > 1 else 25.0))
        self.status.emit("VIDEO SOURCE CONNECTED")
        next_frame = time.perf_counter()
        while self._running:
            ok, frame = capture.read()
            if not ok:
                capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            self.mailbox.publish(frame)
            next_frame += interval
            delay = next_frame - time.perf_counter()
            if delay > 0:
                self.msleep(max(1, int(delay * 1000)))
            else:
                next_frame = time.perf_counter()
        capture.release()
        self.status.emit("VIDEO SOURCE STOPPED")


class MonocularDepthWorker(QThread):
    status = Signal(str)
    depth_ready = Signal(object, object, int, int, float)
    failed = Signal(str)

    def __init__(self, mailbox, parent=None):
        super().__init__(parent)
        self.mailbox = mailbox
        self._running = True
        self._last_sequence = -1

    def stop(self):
        self._running = False
        # MiDaS may still be downloading/loading weights on first launch.
        self.wait(30000)

    def run(self):
        try:
            import cv2
            import numpy as np
            import torch

            torch.set_num_threads(2)
            use_cuda = torch.cuda.is_available()
            device = torch.device("cuda" if use_cuda else "cpu")
            self.status.emit("LOADING MIDAS SMALL DEPTH MODEL")
            model = torch.hub.load("intel-isl/MiDaS", "MiDaS_small")
            model.to(device).eval()
            transforms = torch.hub.load("intel-isl/MiDaS", "transforms")
            transform = transforms.small_transform
            self.device_ready.emit("CUDA" if use_cuda else "CPU")\n            self.status.emit("DEPTH MODEL READY / " + ("CUDA" if use_cuda else "CPU"))
        except Exception as exc:
            self.failed.emit(
                "Depth model unavailable. First run requires PyTorch and internet access "
                "to download MiDaS Small weights. " + str(exc)
            )
            return

        while self._running:
            frame, sequence = self.mailbox.latest(self._last_sequence)
            if frame is None or sequence == self._last_sequence:
                self.msleep(20)
                continue
            self._last_sequence = sequence
            started = time.perf_counter()
            try:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                # The source frame and preview remain full resolution. MiDaS uses
                # its native small-model tensor size internally for inference.
                input_batch = transform(rgb).to(device)
                with torch.inference_mode():
                    prediction = model(input_batch)
                    prediction = torch.nn.functional.interpolate(
                        prediction.unsqueeze(1),
                        size=(144, 256),
                        mode="bicubic",
                        align_corners=False,
                    ).squeeze()
                depth = prediction.detach().float().cpu().numpy()
                depth = cv2.normalize(depth, None, 0.0, 1.0, cv2.NORM_MINMAX)
                # MiDaS returns relative inverse depth: invert to approximate distance.
                depth = 0.55 + (1.0 - depth) * 4.2
                color = cv2.resize(rgb, (256, 144), interpolation=cv2.INTER_AREA)
                elapsed = time.perf_counter() - started
                self.depth_ready.emit(depth.astype(np.float32), color, 256, 144, elapsed)
            except Exception as exc:
                self.failed.emit("Depth inference failed: " + str(exc))
                self.msleep(250)


class VideoTo3DPage(QWidget):
    """Convert a monocular parking/vehicle video into a navigable relative-depth point cloud."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("VideoTo3DPage")
        self.setStyleSheet("""
            QWidget#VideoTo3DPage { background:#06111a; color:#dceef4; }
            QFrame#Panel { background:#091a25; border:1px solid #203b49; border-radius:5px; }
            QLabel#Eyebrow { color:#79a0ae; font-size:8px; font-weight:900; letter-spacing:1.5px; }
            QLabel#Value { color:#eaffff; font-size:19px; font-weight:900; }
            QLabel#Status { color:#66e4d8; font:800 9px 'DejaVu Sans Mono'; }
            QPushButton { background:#102633; border:1px solid #2a4c5b; color:#c8dce4; padding:8px 12px; font-size:9px; font-weight:900; }
            QPushButton:hover { border-color:#62e8e2; color:#f0ffff; }
            QPushButton#Primary { background:#54e5d8; color:#06202a; border:0; }
        """)
        self.mailbox = FrameMailbox()
        self.capture_worker = None
        self.depth_worker = None
        self.latest_frame = None
        self.last_depth_at = 0.0

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(8)
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("AEROS  /  VIDEO-TO-3D RECONSTRUCTION")
        title.setStyleSheet("color:#eafaff;font-size:16px;font-weight:900;letter-spacing:1.8px;")
        subtitle = QLabel("MONOCULAR DEPTH ESTIMATION  •  POINT-CLOUD RECONSTRUCTION  •  3D SCENE INSPECTION")
        subtitle.setObjectName("Eyebrow")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.status = QLabel("SYSTEM STANDBY")
        self.status.setObjectName("Status")
        header.addWidget(self.status)
        root.addLayout(header)

        controls = QFrame()
        controls.setObjectName("Panel")
        control_row = QHBoxLayout(controls)
        control_row.setContentsMargins(9, 7, 9, 7)
        self.open_button = QPushButton("OPEN VIDEO")
        self.open_button.setObjectName("Primary")
        self.open_button.clicked.connect(self.open_video)
        self.start_button = QPushButton("START 3D RECONSTRUCTION")
        self.start_button.clicked.connect(self.start_pipeline)
        self.stop_button = QPushButton("STOP")
        self.stop_button.clicked.connect(self.stop_pipeline)
        self.stop_button.setEnabled(False)
        self.source_label = QLabel("NO VIDEO SOURCE SELECTED")
        self.source_label.setStyleSheet("color:#8ca8b5;font:9px 'DejaVu Sans Mono';")
        control_row.addWidget(self.open_button)
        control_row.addWidget(self.start_button)
        control_row.addWidget(self.stop_button)
        control_row.addWidget(self.source_label, 1)
        root.addWidget(controls)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.camera_panel = QFrame()
        self.camera_panel.setObjectName("Panel")
        camera_layout = QVBoxLayout(self.camera_panel)
        camera_layout.setContentsMargins(8, 8, 8, 8)
        camera_layout.addWidget(self._eyebrow("01  SOURCE VIDEO / FULL RESOLUTION"))
        self.video_view = QLabel("OPEN A PARKING-AREA OR VEHICLE CAMERA VIDEO")
        self.video_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_view.setMinimumSize(420, 300)
        self.video_view.setStyleSheet("background:#02090e;border:1px solid #1c3948;color:#66818e;font-size:10px;font-weight:800;")
        camera_layout.addWidget(self.video_view, 1)

        self.scene_panel = QFrame()
        self.scene_panel.setObjectName("Panel")
        scene_layout = QVBoxLayout(self.scene_panel)
        scene_layout.setContentsMargins(8, 8, 8, 8)
        scene_layout.addWidget(self._eyebrow("02  RECONSTRUCTED 3D DEPTH SCENE"))
        if QWebEngineView is not None and VIEWER_HTML.is_file():
            self.web = QWebEngineView(self.scene_panel)
            self.web.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
            self.web.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
            self.web.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
            self.web.load(QUrl.fromLocalFile(str(VIEWER_HTML)))
            scene_layout.addWidget(self.web, 1)
        else:
            self.web = None
            fallback = QLabel("3D VIEW REQUIRES PySide6 QtWebEngine AND hud/three/video_to_3d.html")
            fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
            fallback.setStyleSheet("color:#f1c76b;background:#071018;padding:24px;")
            scene_layout.addWidget(fallback, 1)

        splitter.addWidget(self.camera_panel)
        splitter.addWidget(self.scene_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

        metrics = QHBoxLayout()
        self.depth_rate = self._metric("DEPTH INFERENCE", "--")
        self.point_count = self._metric("3D POINTS", "0")
        self.compute_device = self._metric("COMPUTE DEVICE", "PENDING")
        self.depth_latency = self._metric("DEPTH LATENCY", "--")
        for widget in (self.depth_rate, self.point_count, self.compute_device, self.depth_latency):
            metrics.addWidget(widget)
        root.addLayout(metrics)

        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self.update_preview)
        self.preview_timer.start(33)

    def _eyebrow(self, text):
        label = QLabel(text)
        label.setObjectName("Eyebrow")
        return label

    def _metric(self, title, value):
        frame = QFrame()
        frame.setObjectName("Panel")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(10, 7, 10, 7)
        label = self._eyebrow(title)
        value_label = QLabel(value)
        value_label.setObjectName("Value")
        layout.addWidget(label)
        layout.addWidget(value_label)
        frame.value_label = value_label
        return frame

    def open_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Parking / Vehicle Camera Video", "",
            "Video files (*.mp4 *.avi *.mov *.mkv *.m4v);;All files (*)"
        )
        if path:
            self.source_label.setText(Path(path).name)
            self.source_path = path
            self.status.setText("VIDEO SOURCE SELECTED")

    def start_pipeline(self):
        source = getattr(self, "source_path", None)
        if not source:
            self.status.setText("SELECT A VIDEO SOURCE FIRST")
            return
        self.stop_pipeline()
        self.mailbox = FrameMailbox()
        self.capture_worker = VideoSourceWorker(source, self.mailbox, self)
        self.depth_worker = MonocularDepthWorker(self.mailbox, self)
        self.capture_worker.status.connect(self.status.setText)
        self.capture_worker.failed.connect(self.status.setText)
        self.depth_worker.status.connect(self.status.setText)
        self.depth_worker.failed.connect(self.status.setText)
        self.depth_worker.depth_ready.connect(self.on_depth_ready)
        self.capture_worker.start()
        self.depth_worker.start()
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.status.setText("STARTING VIDEO + MONOCULAR DEPTH PIPELINE")

    def stop_pipeline(self):
        for worker in (self.capture_worker, self.depth_worker):
            if worker and worker.isRunning():
                worker.stop()
        self.capture_worker = None
        self.depth_worker = None
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)

    def update_preview(self):
        if not self.capture_worker or not self.capture_worker.isRunning():
            return
        frame, _ = self.mailbox.latest()
        if frame is None:
            return
        self.latest_frame = frame
        import cv2
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        image = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(image)
        self.video_view.setPixmap(pixmap.scaled(
            self.video_view.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        ))

    def on_depth_ready(self, depth, color, width, height, elapsed):
        if self.web is not None:
            depth_values = ",".join(f"{float(v):.4f}" for v in depth.reshape(-1))
            color_values = ",".join(str(int(v)) for v in color.reshape(-1))
            script = f"window.setDepthFrame([{depth_values}],[{color_values}],{width},{height});"
            self.web.page().runJavaScript(script)
        self.point_count.value_label.setText(f"{width * height:,}")
        self.depth_latency.value_label.setText(f"{elapsed * 1000:.0f} ms")
        self.depth_rate.value_label.setText(f"{1.0 / max(elapsed, 1e-3):.1f} FPS")

    def closeEvent(self, event):
        self.stop_pipeline()
        super().closeEvent(event)
