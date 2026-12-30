"""Vehicle entry surveillance HUD with video-file input, detection, ANPR and local event log."""

from datetime import datetime
import os
import re
import sqlite3
import time
import threading

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QAbstractItemView,
)

DB_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "aeros_hud")
DB_PATH = os.path.join(DB_DIR, "vehicle_events.sqlite3")
VEHICLE_CLASSES = {"car", "motorcycle", "bus", "truck"}
CLASS_NAMES = {0: "person", 2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}


class VehicleEventStore:
    """Local-only vehicle registry and passage-event database."""

    def __init__(self, path=DB_PATH):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        with sqlite3.connect(self.path) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS vehicles (
                    plate TEXT PRIMARY KEY, label TEXT NOT NULL DEFAULT '',
                    first_seen TEXT NOT NULL, last_seen TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS passages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL, plate TEXT NOT NULL DEFAULT '',
                    vehicle_type TEXT NOT NULL, confidence REAL NOT NULL DEFAULT 0,
                    registered INTEGER NOT NULL DEFAULT 0, snapshot BLOB
                )
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(passages)")}
            if "track_id" not in columns:
                db.execute("ALTER TABLE passages ADD COLUMN track_id INTEGER")
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_passages_time ON passages(timestamp)"
            )

    def register(self, plate, label=""):
        plate = normalize_plate(plate)
        if len(plate) < 4:
            raise ValueError("Enter a valid license plate (at least 4 characters).")
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        with sqlite3.connect(self.path) as db:
            db.execute(
                """
                INSERT INTO vehicles(plate,label,first_seen,last_seen) VALUES(?,?,?,?)
                ON CONFLICT(plate) DO UPDATE SET label=excluded.label,last_seen=excluded.last_seen
            """,
                (plate, label.strip(), now, now),
            )
        return plate

    def is_registered(self, plate):
        if not plate:
            return False
        with sqlite3.connect(self.path) as db:
            return (
                db.execute("SELECT 1 FROM vehicles WHERE plate=?", (plate,)).fetchone()
                is not None
            )

    def passage(self, plate, vehicle_type, confidence, snapshot=None, track_id=None):
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        registered = self.is_registered(plate)
        with sqlite3.connect(self.path) as db:
            db.execute(
                """
                INSERT INTO passages(timestamp,plate,vehicle_type,confidence,registered,snapshot,track_id)
                VALUES(?,?,?,?,?,?,?)
            """,
                (
                    now,
                    plate or "",
                    vehicle_type,
                    float(confidence),
                    int(registered),
                    snapshot,
                    track_id,
                ),
            )
        return now, registered

    def update_track_plate(self, track_id, plate):
        plate = normalize_plate(plate)
        registered = self.is_registered(plate)
        with sqlite3.connect(self.path) as db:
            db.execute(
                """
                UPDATE passages SET plate=?, registered=?
                WHERE id=(SELECT id FROM passages WHERE track_id=? ORDER BY id DESC LIMIT 1)
                """,
                (plate, int(registered), track_id),
            )
        return registered

    def recent(self, limit=100):
        with sqlite3.connect(self.path) as db:
            return db.execute(
                """
                SELECT timestamp,plate,vehicle_type,confidence,registered
                FROM passages ORDER BY id DESC LIMIT ?
            """,
                (limit,),
            ).fetchall()

    def counts(self):
        with sqlite3.connect(self.path) as db:
            vehicles = db.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
            passages = db.execute("SELECT COUNT(*) FROM passages").fetchone()[0]
        return vehicles, passages


def normalize_plate(value):
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


class VehicleVideoWorker(QThread):
    frame_ready = Signal(QImage, object, float)
    status = Signal(str)
    event = Signal(dict)
    failed = Signal(str)

    def __init__(self, source, store, parent=None):
        super().__init__(parent)
        self.source = source
        self.store = store
        self._running = True
        self._paused = False
        self._pause_lock = threading.Lock()

    def stop(self):
        self._running = False
        self.wait(4000)

    def set_paused(self, paused):
        with self._pause_lock:
            self._paused = bool(paused)

    def run(self):
        try:
            import cv2
            from ultralytics import YOLO
        except ImportError as exc:
            self.failed.emit(
                "Vehicle AI dependencies are missing. Install with: "
                "python3 -m pip install -r requirements-vehicle-vision.txt "
                f"(missing: {exc})"
            )
            return

        capture = cv2.VideoCapture(self.source)
        if not capture.isOpened():
            self.failed.emit(f"Could not open video source: {self.source}")
            return

        capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.status.emit("LOADING VEHICLE + LICENSE-PLATE MODELS...")
        try:
            model = YOLO("yolov8n.pt")
        except Exception as exc:
            capture.release()
            self.failed.emit(f"Vehicle detector initialization failed: {exc}")
            return

        plate_model = None
        try:
            from huggingface_hub import hf_hub_download

            plate_weights = hf_hub_download(
                repo_id="morsetechlab/yolov11-license-plate-detection",
                filename="license-plate-finetune-v1n.pt",
            )
            plate_model = YOLO(plate_weights)
            self.status.emit("VEHICLE + LICENSE-PLATE DETECTORS ONLINE")
        except Exception as exc:
            self.status.emit(f"PLATE DETECTOR UNAVAILABLE: {exc}")

        reader = None
        try:
            import easyocr

            reader = easyocr.Reader(["en"], gpu=False, verbose=False)
            self.status.emit("AI ONLINE / VEHICLE + PERSON + PLATE OCR")
        except Exception as exc:
            self.status.emit(f"AI ONLINE / OCR UNAVAILABLE: {exc}")

        tracks = {}
        next_track = 1
        last_event = {}
        last_frame_time = time.perf_counter()
        frame_index = 0

        while self._running:
            with self._pause_lock:
                paused = self._paused
            if paused:
                self.msleep(60)
                continue

            ok, frame = capture.read()
            if not ok:
                self.status.emit("VIDEO COMPLETE")
                break
            frame_index += 1
            height, width = frame.shape[:2]
            if width > 1280:
                scale = 1280 / width
                frame = cv2.resize(frame, (1280, int(height * scale)))
                height, width = frame.shape[:2]

            # Publish the live image before AI inference so the UI is not held
            # hostage by a slow detector. AI runs on alternating frames.
            raw_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            raw_image = QImage(
                raw_rgb.data, width, height, width * 3, QImage.Format.Format_RGB888
            ).copy()
            self.frame_ready.emit(raw_image, [], 0.0)

            detections = []
            if frame_index % 2 == 0:
                try:
                    result = model.predict(
                        frame, imgsz=416, conf=0.35, verbose=False, device=None
                    )[0]
                except Exception as exc:
                    self.failed.emit(f"Object detection failed: {exc}")
                    break
            else:
                result = None

            for item in result.boxes if result is not None else []:
                cls_id = int(item.cls[0])
                label = CLASS_NAMES.get(cls_id)
                if label not in VEHICLE_CLASSES and label != "person":
                    continue
                x1, y1, x2, y2 = [int(v) for v in item.xyxy[0].tolist()]
                confidence = float(item.conf[0])
                detections.append(
                    {
                        "bbox": (x1, y1, x2, y2),
                        "type": label,
                        "confidence": confidence,
                        "track": None,
                        "plate": "",
                    }
                )

            # Lightweight IoU association keeps stable IDs without a second tracking model.
            used = set()
            for det in detections:
                best_id, best_iou = None, 0.0
                ax1, ay1, ax2, ay2 = det["bbox"]
                for track_id, old in tracks.items():
                    if track_id in used or old["type"] != det["type"]:
                        continue
                    bx1, by1, bx2, by2 = old["bbox"]
                    ix1, iy1, ix2, iy2 = (
                        max(ax1, bx1),
                        max(ay1, by1),
                        min(ax2, bx2),
                        min(ay2, by2),
                    )
                    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
                    union = (
                        (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
                    )
                    iou = inter / union if union > 0 else 0
                    if iou > best_iou:
                        best_id, best_iou = track_id, iou
                if best_id is None or best_iou < 0.22:
                    best_id = next_track
                    next_track += 1
                used.add(best_id)
                det["track"] = best_id
                tracks[best_id] = {
                    "bbox": det["bbox"],
                    "type": det["type"],
                    "last": frame_index,
                }

            # Detect the plate region first, then OCR only the cropped plate.
            # This is substantially more suitable than OCR over the entire vehicle.
            if plate_model is not None and reader is not None and frame_index % 8 == 0:
                for det in detections:
                    if det["type"] not in VEHICLE_CLASSES:
                        continue
                    x1, y1, x2, y2 = det["bbox"]
                    vehicle_crop = frame[
                        max(0, y1) : min(height, y2), max(0, x1) : min(width, x2)
                    ]
                    if vehicle_crop.size == 0:
                        continue
                    try:
                        plate_result = plate_model.predict(
                            vehicle_crop, imgsz=640, conf=0.25, verbose=False
                        )[0]
                        if len(plate_result.boxes) == 0:
                            continue
                        plate_box = max(
                            plate_result.boxes, key=lambda box: float(box.conf[0])
                        )
                        px1, py1, px2, py2 = [
                            int(v) for v in plate_box.xyxy[0].tolist()
                        ]
                        plate_crop = vehicle_crop[
                            max(0, py1) : min(vehicle_crop.shape[0], py2),
                            max(0, px1) : min(vehicle_crop.shape[1], px2),
                        ]
                        if plate_crop.size == 0:
                            continue
                        # Upscale small plates before OCR.
                        ph, pw = plate_crop.shape[:2]
                        if pw < 320:
                            factor = 320 / max(1, pw)
                            plate_crop = cv2.resize(
                                plate_crop,
                                (320, max(32, int(ph * factor))),
                                interpolation=cv2.INTER_CUBIC,
                            )
                        candidates = reader.readtext(
                            plate_crop,
                            detail=1,
                            paragraph=False,
                            allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
                        )
                        ranked = []
                        for _, text, score in candidates:
                            plate = normalize_plate(text)
                            if 4 <= len(plate) <= 10 and float(score) >= 0.30:
                                ranked.append((float(score), plate))
                        if ranked:
                            det["plate"] = max(ranked)[1]
                    except Exception:
                        pass
            elif reader is not None and frame_index % 8 == 0:
                # Keep a best-effort fallback when the dedicated plate model
                # cannot be downloaded or initialized.
                for det in detections:
                    if det["type"] not in VEHICLE_CLASSES:
                        continue
                    x1, y1, x2, y2 = det["bbox"]
                    crop = frame[
                        max(0, y1) : min(height, y2), max(0, x1) : min(width, x2)
                    ]
                    if crop.size == 0:
                        continue
                    try:
                        candidates = reader.readtext(
                            crop,
                            detail=1,
                            paragraph=False,
                            allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
                        )
                        ranked = [
                            (float(score), normalize_plate(text))
                            for _, text, score in candidates
                            if 4 <= len(normalize_plate(text)) <= 10
                            and float(score) >= 0.40
                        ]
                        if ranked:
                            det["plate"] = max(ranked)[1]
                    except Exception:
                        pass

            # Log once per tracked vehicle passage; OCR updates are attached to the same track.
            for det in detections:
                if det["type"] not in VEHICLE_CLASSES:
                    continue
                track_id = det["track"]
                plate = det["plate"]
                prior = last_event.get(track_id)
                if prior is None or (plate and prior.get("plate") != plate):
                    snapshot = None
                    try:
                        ok_jpg, encoded = cv2.imencode(
                            ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 72]
                        )
                        if ok_jpg:
                            snapshot = encoded.tobytes()
                    except Exception:
                        pass
                    timestamp, registered = self.store.passage(
                        plate, det["type"], det["confidence"], snapshot, track_id
                    )
                    last_event[track_id] = {"plate": plate, "time": timestamp}
                    self.event.emit(
                        {
                            "timestamp": timestamp,
                            "plate": plate or "PLATE PENDING",
                            "type": det["type"].upper(),
                            "confidence": det["confidence"],
                            "registered": registered,
                            "track": track_id,
                        }
                    )
                elif plate and not prior.get("plate"):
                    prior["plate"] = plate
                    registered = self.store.update_track_plate(track_id, plate)
                    self.event.emit(
                        {
                            "timestamp": prior["time"],
                            "plate": plate,
                            "type": det["type"].upper(),
                            "confidence": det["confidence"],
                            "registered": registered,
                            "track": track_id,
                        }
                    )

            # Expire tracks that have left the frame.
            tracks = {k: v for k, v in tracks.items() if frame_index - v["last"] < 18}

            for det in detections:
                x1, y1, x2, y2 = det["bbox"]
                person = det["type"] == "person"
                color = (50, 230, 220) if person else (70, 235, 150)
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                text = f"{det['type'].upper()}  TRK-{det['track']:03d}"
                if det["plate"]:
                    text += f"  /  {det['plate']}"
                (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
                label_y = max(20, y1 - 8)
                cv2.rectangle(
                    frame,
                    (x1, label_y - th - 7),
                    (x1 + tw + 8, label_y + 3),
                    (5, 17, 26),
                    -1,
                )
                cv2.putText(
                    frame,
                    text,
                    (x1 + 4, label_y - 2),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.48,
                    color,
                    1,
                    cv2.LINE_AA,
                )

            now = time.perf_counter()
            fps = 1.0 / max(0.001, now - last_frame_time)
            last_frame_time = now
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = QImage(
                rgb.data, width, height, width * 3, QImage.Format.Format_RGB888
            ).copy()
            self.frame_ready.emit(image, detections, fps)

        capture.release()


class VehicleSurveillancePage(QWidget):
    """Video-first vehicle and pedestrian surveillance console."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.store = VehicleEventStore()
        self.worker = None
        self.latest_plate = ""
        self.setObjectName("VehicleSurveillancePage")
        self.setStyleSheet("""
            QWidget#VehicleSurveillancePage { background:#050d16; color:#dcecf3; }
            QFrame#Panel { background:#091824; border:1px solid #1b3a49; }
            QLabel#Kicker { color:#6f9aaa; font-size:8px; font-weight:900; letter-spacing:1.6px; }
            QLabel#Value { color:#e9ffff; font-size:23px; font-weight:900; }
            QLabel#Mono { color:#65e8df; font-family:'DejaVu Sans Mono'; font-size:9px; font-weight:800; }
            QLabel#Muted { color:#819ba8; font-size:9px; }
            QPushButton { background:#102632; border:1px solid #315362; color:#cde5ed; padding:8px 12px; font-size:9px; font-weight:900; }
            QPushButton:hover { border-color:#62eee4; color:white; }
            QPushButton#Primary { background:#54e5d8; color:#041923; border-color:#83fff5; }
            QLineEdit { background:#06121c; color:#eaffff; border:1px solid #315362; padding:8px; font-family:'DejaVu Sans Mono'; }
            QTableWidget { background:#06131e; color:#c7dce5; gridline-color:#1a3543; border:1px solid #1a3543; font-size:9px; }
            QHeaderView::section { background:#102532; color:#79a7b6; border:0; padding:7px; font-size:8px; font-weight:900; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 13, 16, 14)
        root.setSpacing(9)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel("AEROS  /  VEHICLE SURVEILLANCE")
        title.setStyleSheet(
            "font-size:18px;font-weight:900;letter-spacing:2px;color:#eaffff;"
        )
        sub = QLabel("ENTRY CONTROL  •  VIDEO ANALYTICS  •  ANPR  •  PASSAGE REGISTER")
        sub.setObjectName("Kicker")
        titles.addWidget(title)
        titles.addWidget(sub)
        header.addLayout(titles)
        header.addStretch()
        self.system_status = QLabel("SYSTEM STANDBY")
        self.system_status.setObjectName("Mono")
        header.addWidget(self.system_status)
        root.addLayout(header)

        ribbon = self._panel()
        row = QHBoxLayout(ribbon)
        row.setContentsMargins(10, 8, 10, 8)
        row.addWidget(self._kicker("VIDEO SOURCE"))
        self.source_label = QLabel("NO VIDEO SELECTED")
        self.source_label.setObjectName("Muted")
        row.addWidget(self.source_label, 1)
        self.open_button = QPushButton("OPEN ENTRY VIDEO")
        self.open_button.setObjectName("Primary")
        self.open_button.clicked.connect(self.open_video)
        row.addWidget(self.open_button)
        self.play_button = QPushButton("▶  START ANALYSIS")
        self.play_button.clicked.connect(self.start_video)
        self.play_button.setEnabled(False)
        row.addWidget(self.play_button)
        self.pause_button = QPushButton("Ⅱ  PAUSE")
        self.pause_button.clicked.connect(self.toggle_pause)
        self.pause_button.setEnabled(False)
        row.addWidget(self.pause_button)
        root.addWidget(ribbon)

        stats = QHBoxLayout()
        self.vehicle_count = self._metric("VEHICLES LOGGED", "00")
        self.registered_count = self._metric("REGISTERED PLATES", "00")
        self.person_count = self._metric("PEDESTRIANS", "00")
        self.fps_value = self._metric("ANALYSIS RATE", "--")
        for panel in (
            self.vehicle_count,
            self.registered_count,
            self.person_count,
            self.fps_value,
        ):
            stats.addWidget(panel, 1)
        root.addLayout(stats)

        body = QHBoxLayout()
        body.setSpacing(9)
        root.addLayout(body, 1)
        center = QVBoxLayout()
        center.addWidget(self._kicker("01  /  LIVE ENTRY CAMERA"))
        self.video = QLabel(
            "SELECT AN ENTRY VIDEO TO INITIALIZE THE SURVEILLANCE PIPELINE"
        )
        self.video.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video.setMinimumSize(640, 430)
        self.video.setStyleSheet(
            "background:#020910;border:1px solid #244858;color:#5d8997;font-family:'DejaVu Sans Mono';font-size:11px;font-weight:800;"
        )
        center.addWidget(self.video, 1)
        self.video_state = QLabel("VIDEO INPUT OFFLINE  /  AI PIPELINE NOT INITIALIZED")
        self.video_state.setObjectName("Mono")
        center.addWidget(self.video_state)
        body.addLayout(center, 3)

        side = self._panel()
        side.setFixedWidth(330)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(12, 12, 12, 12)
        side_layout.setSpacing(8)
        side_layout.addWidget(self._kicker("02  /  VEHICLE IDENTIFICATION"))
        side_layout.addWidget(self._heading("PLATE REGISTRATION"))
        self.plate_input = QLineEdit()
        self.plate_input.setPlaceholderText("ENTER / CORRECT LICENSE PLATE")
        side_layout.addWidget(self.plate_input)
        self.vehicle_label = QLineEdit()
        self.vehicle_label.setPlaceholderText("VEHICLE LABEL  (OPTIONAL)")
        side_layout.addWidget(self.vehicle_label)
        self.register_button = QPushButton("＋  REGISTER VEHICLE")
        self.register_button.setObjectName("Primary")
        self.register_button.clicked.connect(self.register_vehicle)
        side_layout.addWidget(self.register_button)
        self.plate_state = QLabel("NO PLATE SELECTED")
        self.plate_state.setObjectName("Mono")
        side_layout.addWidget(self.plate_state)
        side_layout.addSpacing(6)
        side_layout.addWidget(self._kicker("03  /  PASSAGE HISTORY"))
        self.events = QTableWidget(0, 5)
        self.events.setHorizontalHeaderLabels(["TIME", "PLATE", "TYPE", "STATE", ""])
        self.events.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.events.verticalHeader().setVisible(False)
        self.events.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.events.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        side_layout.addWidget(self.events, 1)
        self.local_note = QLabel(
            "LOCAL DATABASE  /  VIDEO FRAMES ARE NOT ARCHIVED. EVENT SNAPSHOTS ARE STORED LOCALLY."
        )
        self.local_note.setObjectName("Muted")
        self.local_note.setWordWrap(True)
        side_layout.addWidget(self.local_note)
        body.addWidget(side)

        self.source = None
        self.paused = False
        self._refresh_stats()
        self._refresh_events()

    def _panel(self):
        frame = QFrame()
        frame.setObjectName("Panel")
        return frame

    def _kicker(self, text):
        label = QLabel(text)
        label.setObjectName("Kicker")
        return label

    def _heading(self, text):
        label = QLabel(text)
        label.setStyleSheet("color:#eaffff;font-size:11px;font-weight:900;")
        return label

    def _metric(self, name, value):
        panel = self._panel()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 8, 10, 8)
        title = self._kicker(name)
        val = QLabel(value)
        val.setObjectName("Value")
        layout.addWidget(title)
        layout.addWidget(val)
        panel.value_label = val
        return panel

    def open_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Entry Surveillance Video",
            "",
            "Video Files (*.mp4 *.avi *.mov *.mkv *.m4v);;All Files (*)",
        )
        if path:
            self.source = path
            self.source_label.setText(os.path.basename(path))
            self.play_button.setEnabled(True)
            self.system_status.setText("VIDEO SOURCE READY")
            self.video_state.setText("READING VIDEO PREVIEW...")
            self.video.setText("LOADING FIRST FRAME...")

            # Show a decoded preview immediately; AI analysis is a separate action.
            try:
                import cv2

                capture = cv2.VideoCapture(path)
                if not capture.isOpened():
                    self.video_state.setText("VIDEO DECODE FAILED")
                    self.video.setText("UNABLE TO DECODE THIS VIDEO FILE")
                    QMessageBox.warning(
                        self,
                        "Video input",
                        "The file was selected, but OpenCV could not open its video stream. "
                        "Try an MP4 (H.264) file or check the OpenCV/FFmpeg installation.",
                    )
                    return
                ok, frame = capture.read()
                capture.release()
                if not ok or frame is None:
                    self.video_state.setText("NO VIDEO FRAMES")
                    self.video.setText("THE VIDEO OPENED, BUT NO FRAME COULD BE READ")
                    QMessageBox.warning(
                        self,
                        "Video input",
                        "The video stream opened, but its first frame could not be decoded.",
                    )
                    return
                height, width = frame.shape[:2]
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = QImage(
                    rgb.data, width, height, width * 3, QImage.Format.Format_RGB888
                ).copy()
                self.video.setPixmap(
                    QPixmap.fromImage(image).scaled(
                        self.video.size(),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                self.video_state.setText(
                    f"VIDEO PREVIEW READY  /  {width} × {height}  /  PRESS START ANALYSIS"
                )
            except ImportError:
                self.video_state.setText("OPENCV NOT INSTALLED")
                self.video.setText("INSTALL OPENCV TO PREVIEW VIDEO")
                QMessageBox.warning(
                    self,
                    "Video input",
                    "OpenCV is required to decode video files. Install opencv-python in the active environment.",
                )
            except Exception as exc:
                self.video_state.setText("VIDEO PREVIEW ERROR")
                self.video.setText("UNABLE TO DISPLAY VIDEO PREVIEW")
                QMessageBox.warning(self, "Video input", str(exc))

    def start_video(self):
        if not self.source:
            return
        if self.worker and self.worker.isRunning():
            return
        self.worker = VehicleVideoWorker(self.source, self.store, self)
        self.worker.frame_ready.connect(self.on_frame)
        self.worker.status.connect(self.on_status)
        self.worker.event.connect(self.on_event)
        self.worker.failed.connect(self.on_failed)
        self.worker.finished.connect(self.on_finished)
        self.play_button.setEnabled(False)
        self.open_button.setEnabled(False)
        self.pause_button.setEnabled(True)
        self.worker.start()
        self.system_status.setText("AI INITIALIZING")

    def toggle_pause(self):
        if not self.worker:
            return
        self.paused = not self.paused
        self.worker.set_paused(self.paused)
        self.pause_button.setText("▶  RESUME" if self.paused else "Ⅱ  PAUSE")
        self.system_status.setText(
            "ANALYSIS PAUSED" if self.paused else "AI SURVEILLANCE ACTIVE"
        )

    def on_frame(self, image, detections, fps):
        pixmap = QPixmap.fromImage(image)
        self.video.setPixmap(
            pixmap.scaled(
                self.video.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        vehicles = sum(1 for d in detections if d["type"] in VEHICLE_CLASSES)
        people = sum(1 for d in detections if d["type"] == "person")
        self.person_count.value_label.setText(f"{people:02d}")
        self.fps_value.value_label.setText(f"{fps:.1f}")
        self.video_state.setText(
            f"DETECTIONS {len(detections):02d}  /  VEHICLES {vehicles:02d}  /  PERSONS {people:02d}  /  {fps:.1f} FPS"
        )
        plates = [d["plate"] for d in detections if d.get("plate")]
        if plates:
            self.latest_plate = plates[0]
            self.plate_input.setText(self.latest_plate)
            registered = self.store.is_registered(self.latest_plate)
            self.plate_state.setText(
                "REGISTERED VEHICLE" if registered else "UNREGISTERED PLATE CANDIDATE"
            )
        self._refresh_stats()

    def on_status(self, text):
        self.system_status.setText(text)

    def on_event(self, event):
        self._refresh_events()
        self._refresh_stats()
        self.plate_state.setText(
            f"{event['plate']}  /  {'REGISTERED' if event['registered'] else 'UNREGISTERED'}"
        )
        if event["plate"] != "PLATE PENDING":
            self.plate_input.setText(event["plate"])

    def on_failed(self, message):
        self.system_status.setText("PIPELINE ERROR")
        QMessageBox.warning(self, "Vehicle surveillance", message)

    def on_finished(self):
        self.open_button.setEnabled(True)
        self.play_button.setEnabled(bool(self.source))
        self.pause_button.setEnabled(False)
        self.system_status.setText("VIDEO COMPLETE / READY")

    def register_vehicle(self):
        try:
            plate = self.store.register(
                self.plate_input.text(), self.vehicle_label.text()
            )
        except ValueError as exc:
            QMessageBox.information(self, "Vehicle registration", str(exc))
            return
        self.plate_input.setText(plate)
        self.plate_state.setText(f"{plate}  /  REGISTERED")
        self.vehicle_label.clear()
        self._refresh_stats()
        self._refresh_events()

    def _refresh_stats(self):
        registered, passages = self.store.counts()
        self.registered_count.value_label.setText(f"{registered:02d}")
        self.vehicle_count.value_label.setText(f"{passages:02d}")

    def _refresh_events(self):
        rows = self.store.recent(80)
        self.events.setRowCount(len(rows))
        for r, row in enumerate(rows):
            timestamp, plate, kind, confidence, registered = row
            values = [
                timestamp[11:19],
                plate or "PENDING",
                kind,
                "REGISTERED" if registered else "UNREGISTERED",
                "",
            ]
            for c, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c == 3:
                    item.setForeground(
                        Qt.GlobalColor.green if registered else Qt.GlobalColor.yellow
                    )
                self.events.setItem(r, c, item)

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
        super().closeEvent(event)
