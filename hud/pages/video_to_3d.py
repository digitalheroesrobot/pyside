"""Parking-camera video to 3D scene reconstruction and vehicle tracking."""

import json
import urllib.request
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal, QUrl
from PySide6.QtGui import QImage, QPixmap
from hud.reconstruction.vehicle_capture import VehicleCaptureManager

from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    QWebEngineSettings = None
    QWebEngineView = None

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PAGE_DIR = PROJECT_ROOT / "hud"
VIEWER_HTML = PAGE_DIR / "three" / "video_to_3d.html"
VIDEO3D_ASSET_DIR = PROJECT_ROOT / "assets" / "models" / "video_to_3d"
VIDEO3D_CACHE_DIR = PROJECT_ROOT / "assets" / "cache" / "torch_hub"
YOLO_MODEL_PATH = VIDEO3D_ASSET_DIR / "yolov8n-seg.pt"
YOLO_MODEL_URL = (
    "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n-seg.pt"
)


def _ensure_project_model_file(path, url):
    """Download a model into the repository's asset directory once."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.stat().st_size > 1024 * 1024:
        return path
    temporary_path = path.with_suffix(path.suffix + ".download")
    try:
        urllib.request.urlretrieve(url, temporary_path)
        if temporary_path.stat().st_size <= 1024 * 1024:
            raise RuntimeError("Downloaded model file is unexpectedly small.")
        temporary_path.replace(path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    return path


class LatestFrame:
    def __init__(self):
        self.lock = threading.Lock()
        self.frame = None
        self.sequence = 0

    def publish(self, frame):
        with self.lock:
            self.frame = frame
            self.sequence += 1

    def latest(self, after=None):
        with self.lock:
            if self.frame is None or (after is not None and self.sequence == after):
                return None, self.sequence
            return self.frame.copy(), self.sequence


class CaptureWorker(QThread):
    status = Signal(str)
    failed = Signal(str)

    def __init__(self, source, mailbox, parent=None):
        super().__init__(parent)
        self.source, self.mailbox = source, mailbox
        self.running = True

    def stop(self):
        self.running = False
        self.wait()

    def run(self):
        try:
            import cv2

            cap = cv2.VideoCapture(self.source)
            if not cap.isOpened():
                self.failed.emit("Unable to open the selected video source.")
                return
            fps = cap.get(cv2.CAP_PROP_FPS)
            interval = 1.0 / min(30.0, max(5.0, fps if fps > 1 else 25.0))
            next_frame = time.perf_counter()
            self.status.emit("VIDEO SOURCE CONNECTED")
            while self.running:
                ok, frame = cap.read()
                if not ok:
                    if isinstance(self.source, str):
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        next_frame = time.perf_counter()
                        continue
                    break
                self.mailbox.publish(frame)
                next_frame += interval
                delay = next_frame - time.perf_counter()
                if delay > 0:
                    self.msleep(max(1, int(delay * 1000)))
                else:
                    next_frame = time.perf_counter()
            cap.release()
            self.status.emit("VIDEO SOURCE STOPPED")
        except Exception as exc:
            self.failed.emit("Video capture error: " + str(exc))


class ReconstructionWorker(QThread):
    status = Signal(str)
    device_ready = Signal(str)
    frame_ready = Signal(object, object, float)
    failed = Signal(str)

    def __init__(self, mailbox, calibration, parent=None):
        super().__init__(parent)
        self.mailbox = mailbox
        self.calibration = calibration
        self.running = True
        self.last_sequence = -1
        self.previous_gray = None
        self.camera_path = [0.0, 0.0, 0.0]
        self.vehicle_history = defaultdict(lambda: deque(maxlen=90))
        self.position_filter = {}
        self.track_last_seen = {}
        self.frame_index = 0
        self.last_inference_time = 0.0
        self.capture_manager = VehicleCaptureManager(
            VIDEO3D_ASSET_DIR / "reconstructed"
        )

    def stop(self):
        self.running = False
        self.wait()

    def _estimate_camera_motion(self, gray, cv2, np, focal):
        """Estimate relative monocular ego-motion; translation scale remains ambiguous."""
        pose = {
            "x": self.camera_path[0],
            "y": self.camera_path[1],
            "z": self.camera_path[2],
            "yaw": 0.0,
        }
        if self.previous_gray is not None:
            p0 = cv2.goodFeaturesToTrack(
                self.previous_gray,
                maxCorners=450,
                qualityLevel=0.01,
                minDistance=8,
                blockSize=7,
            )
            if p0 is not None and len(p0) >= 12:
                p1, status, _ = cv2.calcOpticalFlowPyrLK(
                    self.previous_gray, gray, p0, None, winSize=(21, 21), maxLevel=3
                )
                if p1 is not None:
                    good0 = p0[status.reshape(-1) == 1]
                    good1 = p1[status.reshape(-1) == 1]
                    if len(good0) >= 10:
                        h, w = gray.shape
                        f = max(1.0, focal)
                        k = np.array(
                            [[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]], dtype=float
                        )
                        essential, _ = cv2.findEssentialMat(
                            good1,
                            good0,
                            k,
                            method=cv2.RANSAC,
                            prob=0.995,
                            threshold=1.5,
                        )
                        if essential is not None and essential.shape == (3, 3):
                            _, rotation, translation, _ = cv2.recoverPose(
                                essential, good1, good0, k
                            )
                            # Unit translation is accumulated as arbitrary relative units.
                            scale = 0.035
                            self.camera_path[0] += float(translation[0, 0]) * scale
                            self.camera_path[1] += float(translation[1, 0]) * scale
                            self.camera_path[2] += float(translation[2, 0]) * scale
                            pose = {
                                "x": self.camera_path[0],
                                "y": self.camera_path[1],
                                "z": self.camera_path[2],
                                "yaw": float(
                                    np.arctan2(rotation[1, 0], rotation[0, 0])
                                ),
                            }
        self.previous_gray = gray
        return pose

    def run(self):
        try:
            import cv2
            import numpy as np
            import torch
            from ultralytics import YOLO

            torch.set_num_threads(2)
            cuda = torch.cuda.is_available()
            device = torch.device("cuda" if cuda else "cpu")
            VIDEO3D_ASSET_DIR.mkdir(parents=True, exist_ok=True)
            VIDEO3D_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            # Keep Torch Hub source code and MiDaS checkpoints inside this project.
            torch.hub.set_dir(str(VIDEO3D_CACHE_DIR))
            self.status.emit("LOADING PROJECT-LOCAL RECONSTRUCTION MODELS")
            depth_model = (
                torch.hub.load("intel-isl/MiDaS", "MiDaS_small").to(device).eval()
            )
            transforms = torch.hub.load("intel-isl/MiDaS", "transforms")
            depth_transform = transforms.small_transform
            local_yolo_weights = _ensure_project_model_file(
                YOLO_MODEL_PATH, YOLO_MODEL_URL
            )
            vehicle_model = YOLO(str(local_yolo_weights))
            self.device_ready.emit("CUDA" if cuda else "CPU")
            self.status.emit("DEPTH + VEHICLE MODELS READY")
        except Exception as exc:
            self.failed.emit(
                "Could not initialize project-local reconstruction models. Run "
                "python scripts/prepare_video_to_3d_assets.py and install "
                "requirements-video-to-3d.txt. " + str(exc)
            )
            return

        while self.running:
            frame, sequence = self.mailbox.latest(self.last_sequence)
            if frame is None:
                self.msleep(15)
                continue
            self.last_sequence = sequence
            started = time.perf_counter()
            try:
                if started - self.last_inference_time < 0.12:
                    self.msleep(5)
                    continue
                self.last_inference_time = started
                h, w = frame.shape[:2]
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                # Calibration focal length is specified in pixels at the source width.
                focal_px = float(self.calibration["focal_px"])
                focal_native = max(1.0, focal_px * 256.0 / max(1, w))
                tensor = depth_transform(rgb).to(device)
                with torch.inference_mode():
                    prediction = depth_model(tensor)
                    prediction = torch.nn.functional.interpolate(
                        prediction.unsqueeze(1),
                        size=(72, 128),
                        mode="bicubic",
                        align_corners=False,
                    ).squeeze()
                relative = prediction.detach().float().cpu().numpy()
                relative = cv2.normalize(relative, None, 0.0, 1.0, cv2.NORM_MINMAX)
                # MiDaS depth is relative. When calibrated, the operator places a
                # known-distance reference at the image center and enters that distance.
                depth = 0.7 + (1.0 - relative) * 7.0
                if self.calibration.get("calibrated"):
                    center = depth[
                        int(depth.shape[0] * 0.40) : int(depth.shape[0] * 0.60),
                        int(depth.shape[1] * 0.40) : int(depth.shape[1] * 0.60),
                    ]
                    reference_depth = (
                        float(np.median(center))
                        if center.size
                        else float(np.median(depth))
                    )
                    depth *= float(self.calibration["reference_distance"]) / max(
                        0.05, reference_depth
                    )
                small_rgb = cv2.resize(rgb, (128, 72), interpolation=cv2.INTER_AREA)

                pose = {"x": 0.0, "y": 0.0, "z": 0.0, "yaw": 0.0}
                results = vehicle_model.track(
                    frame,
                    persist=True,
                    tracker="bytetrack.yaml",
                    classes=[2, 3, 5, 7],
                    conf=0.30,
                    imgsz=640,
                    device=0 if cuda else "cpu",
                    verbose=False,
                )
                vehicles = []
                result = results[0] if results else None
                if (
                    result is not None
                    and result.boxes is not None
                    and result.masks is not None
                ):
                    boxes = result.boxes
                    xyxy = boxes.xyxy.detach().cpu().numpy()
                    confs = boxes.conf.detach().cpu().numpy()
                    ids = (
                        boxes.id.detach().cpu().numpy().astype(int)
                        if boxes.id is not None
                        else np.arange(len(xyxy))
                    )
                    classes = boxes.cls.detach().cpu().numpy().astype(int)
                    masks = result.masks.data.detach().float().cpu().numpy()
                    names = result.names
                    for index, (box, confidence, track_id, class_id) in enumerate(
                        zip(xyxy, confs, ids, classes)
                    ):
                        if index >= len(masks):
                            continue
                        label = names.get(int(class_id), "vehicle")
                        x1, y1, x2, y2 = [int(v) for v in box]
                        mask = (
                            cv2.resize(
                                masks[index], (128, 72), interpolation=cv2.INTER_NEAREST
                            )
                            > 0.5
                        )
                        sx1, sx2 = (
                            max(0, min(127, int(x1 * 128 / w))),
                            max(1, min(128, int(x2 * 128 / w))),
                        )
                        sy1, sy2 = (
                            max(0, min(71, int(y1 * 72 / h))),
                            max(1, min(72, int(y2 * 72 / h))),
                        )
                        roi = np.zeros_like(mask, dtype=bool)
                        roi[sy1:sy2, sx1:sx2] = True
                        mask &= roi
                        # Close small segmentation gaps so the reconstructed body surface
                        # remains continuous without changing the detected outer silhouette.
                        mask = cv2.morphologyEx(
                            mask.astype(np.uint8),
                            cv2.MORPH_CLOSE,
                            np.ones((3, 3), dtype=np.uint8),
                            iterations=1,
                        ).astype(bool)
                        # Preserve original-resolution, alpha-masked observations for
                        # the offline vehicle-mesh reconstruction stage.
                        capture_count = self.capture_manager.capture(
                            frame,
                            masks[index] > 0.5,
                            box,
                            int(track_id),
                            label,
                            float(confidence),
                            self.frame_index,
                        )
                        yy, xx = np.where(mask)
                        if len(xx) < 12:
                            continue

                        # Build a textured, depth-aware triangle mesh from the actual
                        # vehicle pixels. Triangles across large depth discontinuities
                        # are rejected to avoid stretching the body across empty space.
                        surface_vertices = []
                        surface_indices = []
                        vertex_lookup = np.full((72, 128), -1, dtype=np.int32)
                        surface_depth = cv2.medianBlur(depth.astype(np.float32), 3)
                        for sy, sx in zip(yy.tolist(), xx.tolist()):
                            sd = float(surface_depth[sy, sx])
                            vertex_lookup[sy, sx] = len(surface_vertices) // 6
                            surface_rgb = small_rgb[sy, sx].astype(np.float32) / 255.0
                            surface_vertices.extend(
                                [
                                    float(
                                        (sx - 63.5)
                                        * sd
                                        / max(1.0, focal_px * 128.0 / max(1, w))
                                    ),
                                    float(
                                        self.calibration["camera_height"]
                                        - (sy - 35.5)
                                        * sd
                                        / max(1.0, focal_px * 128.0 / max(1, w))
                                    ),
                                    float(-sd),
                                    float(surface_rgb[0]),
                                    float(surface_rgb[1]),
                                    float(surface_rgb[2]),
                                ]
                            )
                        for sy, sx in zip(yy.tolist(), xx.tolist()):
                            if sx + 1 >= 128 or sy + 1 >= 72:
                                continue
                            a = int(vertex_lookup[sy, sx])
                            b = int(vertex_lookup[sy, sx + 1])
                            c = int(vertex_lookup[sy + 1, sx])
                            d = int(vertex_lookup[sy + 1, sx + 1])
                            if min(a, b, c, d) < 0:
                                continue
                            da, db = (
                                float(surface_depth[sy, sx]),
                                float(surface_depth[sy, sx + 1]),
                            )
                            dc, dd = (
                                float(surface_depth[sy + 1, sx]),
                                float(surface_depth[sy + 1, sx + 1]),
                            )
                            if max(abs(da - db), abs(da - dc), abs(da - dd)) > 0.55:
                                continue
                            surface_indices.extend([a, c, b, b, c, d])

                        # Extract the visible vehicle silhouette from the segmentation mask.
                        contours, _ = cv2.findContours(
                            mask.astype(np.uint8),
                            cv2.RETR_EXTERNAL,
                            cv2.CHAIN_APPROX_NONE,
                        )
                        outline_points = []
                        if contours:
                            contour = max(contours, key=cv2.contourArea)
                            if cv2.contourArea(contour) >= 12.0:
                                contour = cv2.approxPolyDP(contour, 0.8, True)
                                contour_xy = contour.reshape(-1, 2)
                                ox = np.clip(contour_xy[:, 0], 0, 127)
                                oy = np.clip(contour_xy[:, 1], 0, 71)
                                od = depth[oy, ox]
                                ofx = max(1.0, focal_px * 128.0 / max(1, w))
                                opx = (ox - 63.5) * od / ofx
                                opy = (
                                    float(self.calibration["camera_height"])
                                    - (oy - 35.5) * od / ofx
                                )
                                opz = -od
                                outline_points = (
                                    np.column_stack((opx, opy, opz))
                                    .reshape(-1)
                                    .tolist()
                                )

                        if len(xx) > 650:
                            take = np.linspace(0, len(xx) - 1, 650).astype(int)
                            xx, yy = xx[take], yy[take]
                        d = depth[yy, xx]
                        fx = max(1.0, focal_px * 128.0 / max(1, w))
                        px = (xx - 63.5) * d / fx
                        py = (
                            float(self.calibration["camera_height"])
                            - (yy - 35.5) * d / fx
                        )
                        pz = -d
                        rgb_values = small_rgb[yy, xx].astype(np.float32) / 255.0
                        shape_points = (
                            np.column_stack((px, py, pz, rgb_values))
                            .reshape(-1)
                            .tolist()
                        )
                        lower = yy >= np.percentile(yy, 70)
                        if not np.any(lower):
                            lower = np.ones_like(yy, dtype=bool)
                        raw_position = np.array(
                            [
                                float(np.median(px[lower])),
                                0.0,
                                float(np.median(pz[lower])),
                            ]
                        )
                        previous = self.position_filter.get(int(track_id))
                        filtered = (
                            raw_position
                            if previous is None
                            else previous * 0.72 + raw_position * 0.28
                        )
                        self.position_filter[int(track_id)] = filtered
                        self.track_last_seen[int(track_id)] = self.frame_index
                        history = self.vehicle_history[int(track_id)]
                        history.append(filtered.tolist())
                        vehicles.append(
                            {
                                "id": int(track_id),
                                "type": label,
                                "confidence": float(confidence),
                                "position": filtered.tolist(),
                                "points": shape_points,
                                "surfaceVertices": surface_vertices,
                                "surfaceIndices": surface_indices,
                                "outline": outline_points,
                                "trail": list(history),
                                "captureFrames": int(capture_count),
                                "reconstructionStatus": "CAPTURE_READY"
                                if capture_count >= 3
                                else "COLLECTING",
                            }
                        )

                # Bound tracker-side state when IDs disappear or a looping video restarts.
                stale_ids = [
                    track_id
                    for track_id, last_seen in self.track_last_seen.items()
                    if self.frame_index - last_seen > 180
                ]
                for stale_id in stale_ids:
                    self.track_last_seen.pop(stale_id, None)
                    self.position_filter.pop(stale_id, None)
                    self.vehicle_history.pop(stale_id, None)
                    self.capture_manager.last_capture.pop(stale_id, None)

                elapsed = time.perf_counter() - started
                payload = {
                    "depth": depth.astype(np.float32).reshape(-1).tolist(),
                    "rgb": small_rgb.reshape(-1).tolist(),
                    "width": 128,
                    "height": 72,
                    "fx": focal_px * 128.0 / max(1, w),
                    "sourceWidth": w,
                    "vehicles": vehicles,
                    "captureFrames": sum(
                        int(vehicle.get("captureFrames", 0)) for vehicle in vehicles
                    ),
                    "captureSets": len(self.capture_manager.frame_records),
                    "cameraPose": pose,
                    "frame": self.frame_index,
                    "calibrated": bool(self.calibration.get("calibrated", False)),
                    "cameraHeight": float(self.calibration["camera_height"]),
                }
                self.frame_index += 1
                self.frame_ready.emit(payload, frame, elapsed)
            except Exception as exc:
                self.failed.emit("3D reconstruction frame failed: " + str(exc))
                self.msleep(100)


class VideoTo3DPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("VideoTo3DPage")
        self.setStyleSheet("""
            QWidget#VideoTo3DPage { background:#06111a; color:#dceef4; }
            QFrame#Panel { background:#091a25; border:1px solid #203b49; border-radius:5px; }
            QLabel#Eyebrow { color:#79a0ae; font-size:8px; font-weight:900; letter-spacing:1.3px; }
            QLabel#Value { color:#eaffff; font-size:18px; font-weight:900; }
            QLabel#Status { color:#66e4d8; font:800 9px 'DejaVu Sans Mono'; }
            QPushButton { background:#102633; border:1px solid #2a4c5b; color:#c8dce4; padding:8px 11px; font-size:9px; font-weight:900; }
            QPushButton:hover { border-color:#62e8e2; color:#f0ffff; }
            QPushButton#Primary { background:#54e5d8; color:#06202a; border:0; }
            QDoubleSpinBox { background:#06131d; border:1px solid #31505d; color:#e6fbff; padding:5px; min-width:82px; }
        """)
        self.mailbox = LatestFrame()
        self.capture_worker = None
        self.reconstruction_worker = None
        self.last_preview_sequence = -1
        self.last_scene_send = 0.0
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(7)
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("AEROS  /  VIDEO-TO-3D RECONSTRUCTION")
        title.setStyleSheet(
            "color:#eafaff;font-size:16px;font-weight:900;letter-spacing:1.5px;"
        )
        subtitle = QLabel(
            "FIXED CCTV  •  VEHICLE TRACKING  •  MULTI-FRAME 3D ASSET CAPTURE"
        )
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
        row = QHBoxLayout(controls)
        row.setContentsMargins(8, 6, 8, 6)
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
        row.addWidget(self.open_button)
        row.addWidget(self.start_button)
        row.addWidget(self.stop_button)
        row.addWidget(self.source_label, 1)
        root.addWidget(controls)

        calibration = QFrame()
        calibration.setObjectName("Panel")
        cr = QHBoxLayout(calibration)
        cr.setContentsMargins(8, 5, 8, 5)
        cr.addWidget(self._eyebrow("CAMERA CALIBRATION"))
        self.focal = self._spin(100, 5000, 900, 1)
        self.camera_height = self._spin(0.2, 30, 2.5, 2)
        self.reference_distance = self._spin(0.5, 100, 5.0, 2)
        self.calibrated = False
        cr.addWidget(QLabel("FOCAL PX"))
        cr.addWidget(self.focal)
        cr.addWidget(QLabel("HEIGHT m"))
        cr.addWidget(self.camera_height)
        cr.addWidget(QLabel("CENTER REF m"))
        cr.addWidget(self.reference_distance)
        self.calibrate_button = QPushButton("APPLY CALIBRATION")
        self.reference_distance.setToolTip(
            "Place a known-distance object at the center of the video and enter its distance in meters."
        )
        self.calibrate_button.setToolTip(
            "Use the center image region as the known-distance reference."
        )
        self.calibrate_button.clicked.connect(self.apply_calibration)
        cr.addWidget(self.calibrate_button)
        cr.addStretch()
        root.addWidget(calibration)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        left = QFrame()
        left.setObjectName("Panel")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(7, 7, 7, 7)
        ll.addWidget(self._eyebrow("01  SOURCE VIDEO / ORIGINAL RESOLUTION"))
        self.video_view = QLabel("OPEN A PARKING-AREA OR VEHICLE CAMERA VIDEO")
        self.video_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_view.setMinimumSize(380, 280)
        self.video_view.setStyleSheet(
            "background:#02090e;border:1px solid #1c3948;color:#66818e;font-size:10px;font-weight:800;"
        )
        ll.addWidget(self.video_view, 1)

        right = QFrame()
        right.setObjectName("Panel")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(7, 7, 7, 7)
        rl.addWidget(self._eyebrow("02  LIVE 3D WORLD / DEPTH + VEHICLE TRACKS"))
        if QWebEngineView is not None and VIEWER_HTML.is_file():
            self.web = QWebEngineView(right)
            self.web.settings().setAttribute(
                QWebEngineSettings.WebAttribute.JavascriptEnabled, True
            )
            self.web.settings().setAttribute(
                QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True
            )
            self.web.settings().setAttribute(
                QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False
            )
            self.web_ready = False
            self.pending_scene_script = None
            self.web.loadFinished.connect(self.on_viewer_loaded)
            self.web.load(QUrl.fromLocalFile(str(VIEWER_HTML)))
            rl.addWidget(self.web, 1)
        else:
            self.web = None
            fallback = QLabel("3D VIEW REQUIRES PySide6 QtWebEngine.")
            fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
            rl.addWidget(fallback, 1)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

        metrics = QHBoxLayout()
        self.depth_rate = self._metric("RECONSTRUCTION", "--")
        self.vehicle_count = self._metric("TRACKED VEHICLES", "0")
        self.capture_count = self._metric("CAPTURED FRAMES", "0")
        self.device_metric = self._metric("COMPUTE", "PENDING")
        self.pose_metric = self._metric("CAMERA MOTION", "RELATIVE")
        for widget in (
            self.depth_rate,
            self.vehicle_count,
            self.capture_count,
            self.device_metric,
            self.pose_metric,
        ):
            metrics.addWidget(widget)
        root.addLayout(metrics)

        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self.update_preview)
        self.preview_timer.start(33)

    def _eyebrow(self, text):
        label = QLabel(text)
        label.setObjectName("Eyebrow")
        return label

    def _spin(self, minimum, maximum, value, decimals):
        box = QDoubleSpinBox()
        box.setRange(minimum, maximum)
        box.setValue(value)
        box.setDecimals(decimals)
        return box

    def _metric(self, title, value):
        frame = QFrame()
        frame.setObjectName("Panel")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(9, 6, 9, 6)
        layout.addWidget(self._eyebrow(title))
        value_label = QLabel(value)
        value_label.setObjectName("Value")
        layout.addWidget(value_label)
        frame.value_label = value_label
        return frame

    def open_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Parking / Vehicle Camera Video",
            "",
            "Video files (*.mp4 *.avi *.mov *.mkv *.m4v);;All files (*)",
        )
        if path:
            self.source_path = path
            self.source_label.setText(Path(path).name)
            self.status.setText("VIDEO SOURCE SELECTED")

    def apply_calibration(self):
        self.calibrated = True
        self.status.setText(
            "CAMERA PARAMETERS APPLIED / METRIC SCALE STILL REFERENCE-DEPENDENT"
        )

    def _calibration(self):
        return {
            "focal_px": self.focal.value(),
            "camera_height": self.camera_height.value(),
            "reference_distance": self.reference_distance.value(),
            "calibrated": self.calibrated,
        }

    def start_pipeline(self):
        source = getattr(self, "source_path", None)
        if not source:
            self.status.setText("SELECT A VIDEO SOURCE FIRST")
            return
        self.stop_pipeline()
        self.mailbox = LatestFrame()
        self.capture_worker = CaptureWorker(source, self.mailbox, self)
        self.reconstruction_worker = ReconstructionWorker(
            self.mailbox, self._calibration(), self
        )
        self.capture_worker.status.connect(self.status.setText)
        self.capture_worker.failed.connect(self.status.setText)
        self.reconstruction_worker.status.connect(self.status.setText)
        self.reconstruction_worker.failed.connect(self.status.setText)
        self.reconstruction_worker.device_ready.connect(
            self.device_metric.value_label.setText
        )
        self.reconstruction_worker.frame_ready.connect(self.on_reconstruction)
        self.capture_worker.start()
        self.reconstruction_worker.start()
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.status.setText(
            "STARTING VEHICLE DETECTION / TRACKING / MULTI-FRAME CAPTURE"
        )

    def stop_pipeline(self):
        for worker in (self.capture_worker, self.reconstruction_worker):
            if worker and worker.isRunning():
                worker.stop()
        self.capture_worker = None
        self.reconstruction_worker = None
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)

    def update_preview(self):
        if not self.capture_worker or not self.capture_worker.isRunning():
            return
        frame, sequence = self.mailbox.latest(self.last_preview_sequence)
        if frame is None:
            return
        self.last_preview_sequence = sequence
        try:
            import cv2

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            image = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
            pixmap = QPixmap.fromImage(image)
            self.video_view.setPixmap(
                pixmap.scaled(
                    self.video_view.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        except Exception:
            pass

    def on_reconstruction(self, payload, frame, elapsed):
        self.vehicle_count.value_label.setText(str(len(payload.get("vehicles", []))))
        self.capture_count.value_label.setText(str(payload.get("captureFrames", 0)))
        self.depth_rate.value_label.setText(
            f"{1.0 / max(elapsed, 1e-3):.1f} FPS  /  {elapsed * 1000:.0f} ms"
        )
        pose = payload.get("cameraPose", {})
        self.pose_metric.value_label.setText(
            f"REL {pose.get('x', 0):+.2f}, {pose.get('z', 0):+.2f}"
        )
        if self.web is not None:
            # Keep only the newest scene until the local Three.js module has loaded.
            script = (
                "if (typeof window.updateReconstruction === 'function') {"
                "window.updateReconstruction("
                + json.dumps(payload, separators=(",", ":"))
                + ");} else { console.error('3D renderer is not ready'); }"
            )
            self.pending_scene_script = script
            if self.web_ready:
                self.web.page().runJavaScript(script)

    def on_viewer_loaded(self, ok):
        self.web_ready = bool(ok)
        if not ok:
            self.status.setText("3D VIEWER HTML LOAD FAILED")
            return
        self.status.setText("3D VIEWER READY / WAITING FOR RECONSTRUCTION")
        if self.pending_scene_script:
            self.web.page().runJavaScript(self.pending_scene_script)
            self.pending_scene_script = None

    def closeEvent(self, event):
        self.preview_timer.stop()
        self.stop_pipeline()
        super().closeEvent(event)
