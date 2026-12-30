"""Vehicle entry surveillance HUD with video-file input, detection, ANPR and local event log."""

from datetime import datetime
import os
import re
import sqlite3
import time
import threading
import queue
from urllib.parse import urlsplit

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


class LatestFrameBuffer:
    """Thread-safe single-frame mailbox; stale frames are replaced, never queued."""

    def __init__(self):
        self.lock = threading.Lock()
        self.frame = None
        self.sequence = 0
        self.paused = False
        self.ended = False
        self.ai_ready = False

    def publish(self, frame):
        with self.lock:
            self.frame = frame
            self.sequence += 1

    def latest(self):
        with self.lock:
            if self.frame is None:
                return None, self.sequence, self.paused, self.ended
            return self.frame, self.sequence, self.paused, self.ended


class VehicleCaptureWorker(QThread):
    """Decode and pace video independently of all AI inference."""

    status = Signal(str)
    failed = Signal(str)

    def __init__(self, source, buffer, parent=None):
        super().__init__(parent)
        self.source = source
        self.buffer = buffer
        self._running = True

    def stop(self):
        self._running = False
        self.wait(3000)

    def run(self):
        try:
            import cv2
        except ImportError:
            with self.buffer.lock:
                self.buffer.ended = True
            self.failed.emit(
                "OpenCV is required. Install requirements-vehicle-vision.txt."
            )
            return
        is_stream = (
            str(self.source)
            .lower()
            .startswith(("rtsp://", "rtsps://", "http://", "https://"))
        )
        self.status.emit(
            "CONNECTING TO IP CAMERA..." if is_stream else "OPENING VIDEO FILE..."
        )
        capture = None

        def open_capture():
            # Prefer FFmpeg for network streams; retain a compatibility fallback.
            if is_stream:
                try:
                    timeout_params = []
                    if hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
                        timeout_params.extend([cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 8000])
                    if hasattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC"):
                        timeout_params.extend([cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000])
                    cap = cv2.VideoCapture(self.source, cv2.CAP_FFMPEG, timeout_params)
                except (TypeError, cv2.error):
                    try:
                        cap = cv2.VideoCapture(self.source, cv2.CAP_FFMPEG)
                    except Exception:
                        cap = cv2.VideoCapture(self.source)
                return cap
            return cv2.VideoCapture(self.source)

        capture = open_capture()
        if not capture.isOpened():
            capture.release()
            with self.buffer.lock:
                self.buffer.ended = True
            self.failed.emit(
                "Could not connect to the selected video source. Check the URL, network, credentials and camera stream path."
            )
            return
        fps = capture.get(cv2.CAP_PROP_FPS)
        frame_interval = 1.0 / min(60.0, max(10.0, fps if fps and fps > 1 else 25.0))
        self.status.emit(
            (
                "IP CAMERA CONNECTED / WAITING FOR AI"
                if is_stream
                else "VIDEO READY / WAITING FOR VEHICLE MODEL"
            )
        )
        while self._running:
            with self.buffer.lock:
                ai_ready = self.buffer.ai_ready
            if ai_ready:
                break
            self.msleep(30)
        next_frame_at = time.perf_counter()
        try:
            while self._running:
                _, _, paused, _ = self.buffer.latest()
                if paused:
                    if is_stream:
                        # Drain live packets while paused so resume does not show stale frames.
                        capture.grab()
                    else:
                        self.msleep(20)
                    next_frame_at = time.perf_counter()
                    continue
                ok, frame = capture.read()
                if not ok:
                    if is_stream and self._running:
                        capture.release()
                        self.status.emit("IP CAMERA INTERRUPTED / RECONNECTING...")
                        reconnected = False
                        for attempt in range(1, 6):
                            if not self._running:
                                break
                            self.msleep(min(1000 * attempt, 3000))
                            candidate = open_capture()
                            if candidate.isOpened():
                                capture = candidate
                                reconnected = True
                                self.status.emit("IP CAMERA RECONNECTED")
                                break
                            candidate.release()
                        if reconnected:
                            next_frame_at = time.perf_counter()
                            continue
                        with self.buffer.lock:
                            self.buffer.ended = True
                        self.failed.emit(
                            "IP camera stream was lost. Reconnection failed after 5 attempts."
                        )
                        break
                    with self.buffer.lock:
                        self.buffer.ended = True
                    self.status.emit("VIDEO COMPLETE")
                    break
                height, width = frame.shape[:2]
                if width > 1280:
                    scale = 1280.0 / width
                    frame = cv2.resize(
                        frame, (1280, int(height * scale)), interpolation=cv2.INTER_AREA
                    )
                self.buffer.publish(frame)
                next_frame_at += frame_interval
                delay = next_frame_at - time.perf_counter()
                if not is_stream and delay > 0:
                    self.msleep(max(1, int(delay * 1000)))
                else:
                    # Network reads are already paced by the camera; never add
                    # a second artificial delay to a live stream.
                    next_frame_at = time.perf_counter()
        finally:
            capture.release()


class _null_context:
    """No-op context manager for the defensive no-PyTorch fallback."""

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


class VehicleInferenceWorker(QThread):
    """Consume only the newest decoded frame; inference can never stall playback."""

    status = Signal(str)
    detections_ready = Signal(list, float)
    event = Signal(dict)
    failed = Signal(str)

    def __init__(self, buffer, store, parent=None):
        super().__init__(parent)
        self.buffer = buffer
        self.store = store
        self._running = True

    def stop(self):
        self._running = False
        self.wait(4000)

    def run(self):
        try:
            import cv2
            from ultralytics import YOLO
        except ImportError as exc:
            with self.buffer.lock:
                self.buffer.ai_ready = True
            self.failed.emit(
                "Vehicle AI dependencies are missing. Install with: "
                "python3 -m pip install -r requirements-vehicle-vision.txt "
                f"(missing: {exc})"
            )
            return

        # Keep CPU work bounded and enable fast NVIDIA math where supported.
        try:
            cv2.setNumThreads(1)
            import torch

            torch.set_num_threads(2)
            use_cuda = bool(torch.cuda.is_available())
            device = 0 if use_cuda else "cpu"
            if use_cuda:
                torch.backends.cudnn.benchmark = True
                torch.backends.cudnn.allow_tf32 = True
                torch.backends.cuda.matmul.allow_tf32 = True
                try:
                    torch.set_float32_matmul_precision("high")
                except Exception:
                    pass
        except Exception:
            torch = None
            use_cuda = False
            device = "cpu"

        self.status.emit(
            "LOADING AI MODELS / CUDA" if use_cuda else "LOADING AI MODELS / CPU"
        )
        try:
            model = YOLO("yolov8n.pt")
            if use_cuda:
                # Prefer a cached TensorRT engine for maximum NVIDIA throughput.
                # Engine export is attempted only when TensorRT is installed;
                # any unsupported GPU/runtime falls back to native CUDA FP16.
                try:
                    import tensorrt  # noqa: F401

                    # Use a resolution-specific engine name so an older
                    # reduced-resolution cache is never loaded accidentally.
                    engine_path = os.path.splitext("yolov8n.pt")[0] + "_416.engine"
                    if not os.path.exists(engine_path):
                        self.status.emit("BUILDING TENSORRT ENGINE / 416 INPUT")
                        exported_engine = model.export(
                            format="engine",
                            imgsz=416,
                            half=True,
                            dynamic=False,
                            batch=1,
                            workspace=2,
                            device=0,
                        )
                        exported_path = str(exported_engine)
                        if (
                            os.path.exists(exported_path)
                            and exported_path != engine_path
                        ):
                            os.replace(exported_path, engine_path)
                    if os.path.exists(engine_path):
                        model = YOLO(engine_path)
                        self.status.emit("TENSORRT ENGINE ACTIVE / 416")
                except Exception as trt_exc:
                    self.status.emit(f"TENSORRT UNAVAILABLE / CUDA FP16: {trt_exc}")
            else:
                self.status.emit("CPU MODE / TENSORRT NOT AVAILABLE")
        except Exception as exc:
            with self.buffer.lock:
                self.buffer.ai_ready = True
            self.failed.emit(f"Vehicle detector initialization failed: {exc}")
            return

        # Start video as soon as the main detector is ready; optional OCR models
        # continue loading without delaying playback.
        with self.buffer.lock:
            self.buffer.ai_ready = True

        # Optional ANPR components load independently. Vehicle tracking starts
        # immediately after the primary detector is ready.
        anpr = {"plate_model": None, "reader": None, "ready": False}
        anpr_lock = threading.Lock()
        anpr_jobs = queue.Queue(maxsize=1)
        anpr_results = {}
        anpr_result_lock = threading.Lock()
        registered_cache = {}

        def is_registered_cached(plate):
            if not plate:
                return False
            if plate not in registered_cache:
                registered_cache[plate] = self.store.is_registered(plate)
            return registered_cache[plate]

        def load_anpr():
            plate_detector = None
            ocr_reader = None
            try:
                from huggingface_hub import hf_hub_download

                weights = hf_hub_download(
                    repo_id="morsetechlab/yolov11-license-plate-detection",
                    filename="license-plate-finetune-v1n.pt",
                )
                plate_detector = YOLO(weights)
                self.status.emit("VEHICLE + PLATE DETECTORS ONLINE")
            except Exception as exc:
                self.status.emit(f"PLATE DETECTOR UNAVAILABLE: {exc}")
            try:
                import easyocr

                ocr_reader = easyocr.Reader(["en"], gpu=use_cuda, verbose=False)
                self.status.emit(
                    "ANPR READY / CUDA" if use_cuda else "ANPR READY / CPU"
                )
            except Exception as exc:
                self.status.emit(f"ANPR OCR UNAVAILABLE: {exc}")
            with anpr_lock:
                anpr["plate_model"] = plate_detector
                anpr["reader"] = ocr_reader
                anpr["ready"] = True

            # ANPR runs on its own bounded worker. It can never stall the
            # primary vehicle detector; stale OCR jobs are dropped, not queued.
            if plate_detector is None or ocr_reader is None:
                return
            while self._running:
                try:
                    jobs = anpr_jobs.get(timeout=0.1)
                except queue.Empty:
                    continue
                try:
                    plate_results = [None] * len(jobs)
                    try:
                        with (
                            torch.inference_mode()
                            if torch is not None
                            else _null_context()
                        ):
                            plate_results = plate_detector.predict(
                                [job[1] for job in jobs],
                                imgsz=320,
                                conf=0.25,
                                batch=min(8, len(jobs)),
                                max_det=4,
                                half=use_cuda,
                                verbose=False,
                                device=device,
                            )
                    except Exception:
                        plate_results = [None] * len(jobs)

                    for (
                        track_id,
                        crop,
                        origin_x,
                        origin_y,
                        frame_w,
                        frame_h,
                    ), pr in zip(jobs, plate_results):
                        try:
                            plate_crop = crop
                            plate_box = None
                            if pr is not None:
                                if len(pr.boxes) == 0:
                                    continue
                                pb = max(pr.boxes, key=lambda box: float(box.conf[0]))
                                px1, py1, px2, py2 = [
                                    int(v) for v in pb.xyxy[0].tolist()
                                ]
                                plate_box = (
                                    max(0, origin_x + px1),
                                    max(0, origin_y + py1),
                                    min(frame_w, origin_x + px2),
                                    min(frame_h, origin_y + py2),
                                )
                                plate_crop = crop[
                                    max(0, py1) : min(crop.shape[0], py2),
                                    max(0, px1) : min(crop.shape[1], px2),
                                ]
                                if plate_crop.size == 0:
                                    continue
                            ph, pw = plate_crop.shape[:2]
                            if pw < 320:
                                factor = 320 / max(1, pw)
                                plate_crop = cv2.resize(
                                    plate_crop,
                                    (320, max(32, int(ph * factor))),
                                    interpolation=cv2.INTER_LINEAR,
                                )
                            candidates = ocr_reader.readtext(
                                plate_crop,
                                detail=1,
                                paragraph=False,
                                decoder="greedy",
                                batch_size=1,
                                workers=0,
                                allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
                            )
                            ranked = [
                                (float(score), normalize_plate(txt))
                                for _, txt, score in candidates
                                if 4 <= len(normalize_plate(txt)) <= 10
                                and float(score) >= 0.30
                            ]
                            if ranked:
                                with anpr_result_lock:
                                    anpr_results[track_id] = (max(ranked)[1], plate_box)
                        except Exception:
                            continue
                finally:
                    anpr_jobs.task_done()

        anpr_thread = threading.Thread(target=load_anpr, daemon=True)
        anpr_thread.start()

        tracks = {}
        next_track = 1
        last_event = {}
        last_plate_scan = {}
        last_sequence = 0
        inference_count = 0
        last_inference_at = time.perf_counter()

        while self._running:
            frame, sequence, paused, ended = self.buffer.latest()
            if paused or frame is None or sequence == last_sequence:
                if ended:
                    break
                self.msleep(8)
                continue
            last_sequence = sequence
            inference_count += 1
            # The mailbox drops stale frames. Keep detector input compact and
            # bound post-processing to the classes and object count we need.
            height, width = frame.shape[:2]
            try:
                with torch.inference_mode() if torch is not None else _null_context():
                    result = model.predict(
                        frame,
                        imgsz=416,
                        conf=0.35,
                        classes=[0, 2, 3, 5, 7],
                        max_det=40,
                        half=use_cuda,
                        verbose=False,
                        device=device,
                        augment=False,
                        agnostic_nms=False,
                        retina_masks=False,
                    )[0]
            except Exception as exc:
                self.failed.emit(f"Object detection failed: {exc}")
                break

            detections = []
            for item in result.boxes:
                cls_id = int(item.cls[0])
                label = CLASS_NAMES.get(cls_id)
                if label not in VEHICLE_CLASSES and label != "person":
                    continue
                x1, y1, x2, y2 = [int(v) for v in item.xyxy[0].tolist()]
                detections.append(
                    {
                        "bbox": (x1, y1, x2, y2),
                        "type": label,
                        "confidence": float(item.conf[0]),
                        "track": None,
                        "plate": "",
                        "plate_bbox": None,
                    }
                )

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
                    iou = inter / union if union > 0 else 0.0
                    if iou > best_iou:
                        best_id, best_iou = track_id, iou
                if best_id is None or best_iou < 0.22:
                    best_id = next_track
                    next_track += 1
                used.add(best_id)
                det["track"] = best_id
                previous_track = tracks.get(best_id, {})
                x1, y1, x2, y2 = det["bbox"]
                center = ((x1 + x2) // 2, (y1 + y2) // 2)
                history = list(previous_track.get("history", []))
                if not history or history[-1] != center:
                    history.append(center)
                history = history[-18:]
                det["trail"] = history
                det["registered"] = is_registered_cached(det.get("plate", ""))
                tracks[best_id] = {
                    "bbox": det["bbox"],
                    "type": det["type"],
                    "last": sequence,
                    "plate": previous_track.get("plate", ""),
                    "plate_bbox": previous_track.get("plate_bbox"),
                    "history": history,
                }

            # Restore the last known plate from each active track before deciding
            # whether another plate scan is needed.
            for det in detections:
                track = tracks.get(det["track"], {})
                if track.get("plate"):
                    det["plate"] = track["plate"]
                if track.get("plate_bbox") is not None:
                    det["plate_bbox"] = track["plate_bbox"]

            # Apply completed OCR results without waiting for ANPR.
            with anpr_result_lock:
                completed_plates = dict(anpr_results)
                anpr_results.clear()
            for det in detections:
                result = completed_plates.get(det["track"])
                if result:
                    det["plate"], det["plate_bbox"] = result

            # Queue only fresh vehicle crops. A full one-slot queue means the
            # ANPR worker is busy, so skip this scan rather than delaying tracking.
            scan_now = time.perf_counter()
            plate_jobs = []
            with anpr_lock:
                anpr_ready = (
                    anpr["ready"]
                    and anpr["plate_model"] is not None
                    and anpr["reader"] is not None
                )
            if anpr_ready:
                for det in detections:
                    if det["type"] not in VEHICLE_CLASSES or det.get("plate"):
                        continue
                    track_id = det["track"]
                    if scan_now - last_plate_scan.get(track_id, 0.0) < 1.5:
                        continue
                    last_plate_scan[track_id] = scan_now
                    x1, y1, x2, y2 = det["bbox"]
                    crop = frame[
                        max(0, y1) : min(height, y2), max(0, x1) : min(width, x2)
                    ]
                    if crop.size:
                        plate_jobs.append(
                            (track_id, crop.copy(), x1, y1, width, height)
                        )
                if plate_jobs:
                    try:
                        anpr_jobs.put_nowait(plate_jobs[:8])
                    except queue.Full:
                        pass

            # Keep the last recognized plate box attached to its vehicle track
            # between OCR passes so the plate HUD does not blink on/off.
            for det in detections:
                track = tracks.get(det["track"], {})
                if det.get("plate"):
                    track["plate"] = det["plate"]
                if det.get("plate_bbox") is not None:
                    track["plate_bbox"] = det["plate_bbox"]
                if track.get("plate") and not det.get("plate"):
                    det["plate"] = track["plate"]
                if det.get("plate_bbox") is None:
                    det["plate_bbox"] = track.get("plate_bbox")
                det["registered"] = is_registered_cached(det.get("plate", ""))

            for det in detections:
                if det["type"] not in VEHICLE_CLASSES:
                    continue
                track_id, plate = det["track"], det["plate"]
                prior = last_event.get(track_id)
                if prior is None:
                    x1, y1, x2, y2 = det["bbox"]
                    vehicle_snapshot = frame[
                        max(0, y1) : min(height, y2),
                        max(0, x1) : min(width, x2),
                    ]
                    ok_jpg, encoded = (
                        cv2.imencode(
                            ".jpg",
                            vehicle_snapshot,
                            [cv2.IMWRITE_JPEG_QUALITY, 60],
                        )
                        if vehicle_snapshot.size
                        else (False, None)
                    )
                    snapshot = encoded.tobytes() if ok_jpg else None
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
                elif plate and not prior["plate"]:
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

            tracks = {k: v for k, v in tracks.items() if sequence - v["last"] < 36}
            active_track_ids = set(tracks)
            last_plate_scan = {
                k: v for k, v in last_plate_scan.items() if k in active_track_ids
            }
            now = time.perf_counter()
            fps = 1.0 / max(0.001, now - last_inference_at)
            last_inference_at = now
            self.detections_ready.emit(detections, fps)

        self.status.emit("AI INFERENCE STOPPED")


class ClickableVideoLabel(QLabel):
    """Video surface that reports clicks in widget coordinates."""

    clicked = Signal(int, int)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(int(event.position().x()), int(event.position().y()))
        super().mousePressEvent(event)


class VehicleSurveillancePage(QWidget):
    """Video-first vehicle and pedestrian surveillance console."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.store = VehicleEventStore()
        self.capture_worker = None
        self.inference_worker = None
        self.frame_buffer = None
        self.latest_detections = []
        self.last_render_sequence = 0
        self.latest_plate = ""
        self.selected_track_id = None
        self.selected_track_last_seen = False
        self._last_frame_width = 0
        self._last_frame_height = 0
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
        self.open_button = QPushButton("OPEN VIDEO FILE")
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

        camera_row = self._panel()
        camera_layout = QHBoxLayout(camera_row)
        camera_layout.setContentsMargins(10, 7, 10, 7)
        camera_layout.addWidget(self._kicker("IP CAMERA URL"))
        self.camera_url_input = QLineEdit()
        self.camera_url_input.setPlaceholderText(
            "rtsp://user:password@camera-ip:554/stream  |  http(s)://..."
        )
        self.camera_url_input.setClearButtonEnabled(True)
        camera_layout.addWidget(self.camera_url_input, 1)
        self.connect_camera_button = QPushButton("CONNECT IP CAMERA")
        self.connect_camera_button.setObjectName("Primary")
        self.connect_camera_button.clicked.connect(self.connect_ip_camera)
        camera_layout.addWidget(self.connect_camera_button)
        root.addWidget(camera_row)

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
        self.video = ClickableVideoLabel(
            "SELECT AN ENTRY VIDEO TO INITIALIZE THE SURVEILLANCE PIPELINE"
        )
        self.video.clicked.connect(self.select_vehicle_at)
        self.video.setCursor(Qt.CursorShape.CrossCursor)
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
        self.render_timer = QTimer(self)
        self.render_timer.setInterval(33)
        self.render_timer.timeout.connect(self.render_latest_frame)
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

    def connect_ip_camera(self):
        url = self.camera_url_input.text().strip()
        try:
            parsed = urlsplit(url)
            valid_url = parsed.scheme.lower() in {
                "rtsp",
                "rtsps",
                "http",
                "https",
            } and bool(parsed.hostname)
            port = parsed.port
        except ValueError:
            valid_url = False
            parsed = None
            port = None
        if not valid_url:
            QMessageBox.information(
                self,
                "IP camera source",
                "Enter a valid RTSP, RTSPS, HTTP or HTTPS camera stream URL.",
            )
            return
        if self.capture_worker and self.capture_worker.isRunning():
            QMessageBox.information(
                self,
                "IP camera source",
                "Wait for the current source to stop before connecting another camera.",
            )
            return
        self.source = url
        # Never display embedded camera credentials or URL query tokens in the HUD.
        host = parsed.hostname or "CAMERA"
        port = f":{port}" if port else ""
        self.source_label.setText(f"{parsed.scheme.upper()} CAMERA  /  {host}{port}")
        self.system_status.setText("IP CAMERA SOURCE SELECTED")
        self.video_state.setText("CONNECTING TO IP CAMERA STREAM...")
        self.video.setText("ESTABLISHING LIVE CAMERA CONNECTION...")
        self.play_button.setEnabled(True)
        self.start_video()

    def start_video(self):
        if not self.source:
            return
        if self.capture_worker and self.capture_worker.isRunning():
            return
        self.frame_buffer = LatestFrameBuffer()
        self.latest_detections = []
        self.last_render_sequence = 0
        self.capture_worker = VehicleCaptureWorker(self.source, self.frame_buffer, self)
        self.inference_worker = VehicleInferenceWorker(
            self.frame_buffer, self.store, self
        )
        self.capture_worker.status.connect(self.on_status)
        self.capture_worker.failed.connect(self.on_failed)
        self.inference_worker.status.connect(self.on_status)
        self.inference_worker.detections_ready.connect(self.on_detections)
        self.inference_worker.event.connect(self.on_event)
        self.inference_worker.failed.connect(self.on_failed)
        self.capture_worker.finished.connect(self.on_finished)
        self.open_button.setEnabled(False)
        self.play_button.setEnabled(False)
        self.pause_button.setEnabled(True)
        self.system_status.setText(
            "IP CAMERA + AI STARTING"
            if str(self.source)
            .lower()
            .startswith(("rtsp://", "rtsps://", "http://", "https://"))
            else "VIDEO + AI STARTING"
        )
        self.render_timer.start()
        self.capture_worker.start()
        self.inference_worker.start()

    def toggle_pause(self):
        if not self.frame_buffer:
            return
        self.paused = not self.paused
        with self.frame_buffer.lock:
            self.frame_buffer.paused = self.paused
        self.pause_button.setText("▶  RESUME" if self.paused else "Ⅱ  PAUSE")
        self.system_status.setText(
            "VIDEO PAUSED" if self.paused else "VIDEO + AI SURVEILLANCE ACTIVE"
        )

    def render_latest_frame(self):
        if not self.frame_buffer:
            return
        frame, sequence, paused, ended = self.frame_buffer.latest()
        if frame is None or sequence == self.last_render_sequence:
            return
        self.last_render_sequence = sequence
        try:
            import cv2
            from PySide6.QtGui import QPainter, QPen, QColor, QFont

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            height, width = rgb.shape[:2]
            self._last_frame_width = width
            self._last_frame_height = height
            image = QImage(
                rgb.data, width, height, width * 3, QImage.Format.Format_RGB888
            ).copy()
            pixmap = QPixmap.fromImage(image)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            hud_scale = max(0.85, min(1.8, width / 1280.0))

            visible_detections = self.latest_detections
            if self.selected_track_id is not None:
                visible_detections = [
                    det
                    for det in self.latest_detections
                    if det.get("track") == self.selected_track_id
                ]
                self.selected_track_last_seen = bool(visible_detections)

            for det in visible_detections:
                x1, y1, x2, y2 = [int(v) for v in det["bbox"]]
                box_w, box_h = max(1, x2 - x1), max(1, y2 - y1)
                if box_w < 2 or box_h < 2:
                    continue
                person = det["type"] == "person"
                verified = bool(det.get("registered"))
                color = (
                    QColor(89, 255, 177)
                    if verified
                    else QColor(72, 235, 255)
                    if det.get("plate")
                    else QColor(255, 190, 76)
                    if not person
                    else QColor(92, 190, 255)
                )
                track_id = int(det.get("track") or 0)
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                confidence = int(float(det.get("confidence", 0.0)) * 100)

                # Motion history: a fading, segmented path behind the live target.
                trail = det.get("trail", [])
                if len(trail) > 1:
                    for idx in range(1, len(trail)):
                        alpha = int(28 + 135 * idx / max(1, len(trail) - 1))
                        painter.setPen(
                            QPen(
                                QColor(color.red(), color.green(), color.blue(), alpha),
                                1.0 + 1.2 * idx / len(trail),
                            )
                        )
                        painter.drawLine(
                            int(trail[idx - 1][0]),
                            int(trail[idx - 1][1]),
                            int(trail[idx][0]),
                            int(trail[idx][1]),
                        )

                # Four separated corner brackets with a subtle double-pass glow.
                corner = max(13, min(31, int(min(box_w, box_h) * 0.20)))
                painter.setPen(
                    QPen(
                        QColor(color.red(), color.green(), color.blue(), 48),
                        6.0,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap,
                    )
                )
                for ax, ay, sx, sy in (
                    (x1, y1, 1, 1),
                    (x2, y1, -1, 1),
                    (x1, y2, 1, -1),
                    (x2, y2, -1, -1),
                ):
                    painter.drawLine(ax, ay, ax + sx * corner, ay)
                    painter.drawLine(ax, ay, ax, ay + sy * corner)
                painter.setPen(
                    QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap)
                )
                for ax, ay, sx, sy in (
                    (x1, y1, 1, 1),
                    (x2, y1, -1, 1),
                    (x1, y2, 1, -1),
                    (x2, y2, -1, -1),
                ):
                    painter.drawLine(ax, ay, ax + sx * corner, ay)
                    painter.drawLine(ax, ay, ax, ay + sy * corner)

                # Fine registration ticks and a center reticle make the target legible.
                painter.setPen(
                    QPen(QColor(color.red(), color.green(), color.blue(), 155), 1)
                )
                tick = max(5, min(12, int(min(box_w, box_h) * 0.07)))
                painter.drawLine(cx - tick, cy, cx + tick, cy)
                painter.drawLine(cx, cy - tick, cx, cy + tick)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(cx - 3, cy - 3, 6, 6)
                painter.drawLine(cx, max(0, y1 - 13), cx, y1 - 5)

                # High-legibility tactical identity panel. Dimensions and fonts
                # scale with source-frame width so the HUD stays readable on HD/4K.
                plate = det.get("plate") or ""
                identity = plate if plate else f"TRACK {track_id:03d}"
                state = (
                    "REGISTERED VEHICLE"
                    if verified
                    else "PLATE IDENTIFIED"
                    if plate
                    else "VEHICLE TRACKING"
                )
                small_px = max(9, int(10 * hud_scale))
                title_px = max(13, int(15 * hud_scale))
                meta_font = QFont("DejaVu Sans Mono")
                meta_font.setPixelSize(small_px)
                meta_font.setBold(True)
                title_font = QFont("DejaVu Sans Mono")
                title_font.setPixelSize(title_px)
                title_font.setBold(True)
                painter.setFont(title_font)
                fm = painter.fontMetrics()
                tag_w = max(
                    int(220 * hud_scale),
                    fm.horizontalAdvance(identity) + int(28 * hud_scale),
                    fm.horizontalAdvance(state) + int(28 * hud_scale),
                )
                tag_w = min(
                    tag_w,
                    max(int(190 * hud_scale), min(int(340 * hud_scale), width - 8)),
                )
                tag_h = int(76 * hud_scale)
                tag_x = max(4, min(x1, width - tag_w - 4))
                tag_y = y1 - tag_h - int(10 * hud_scale)
                if tag_y < 4:
                    tag_y = min(height - tag_h - 4, y2 + int(10 * hud_scale))
                tag_y = max(4, tag_y)

                # Opaque dark plate with a bright edge prevents video detail
                # from bleeding through the text glyphs.
                painter.fillRect(tag_x, tag_y, tag_w, tag_h, QColor(1, 9, 16, 248))
                painter.setPen(
                    QPen(
                        QColor(color.red(), color.green(), color.blue(), 150),
                        1.2 * hud_scale,
                    )
                )
                painter.drawRect(tag_x, tag_y, tag_w, tag_h)
                painter.setPen(QPen(color, 3.0 * hud_scale))
                painter.drawLine(tag_x, tag_y, tag_x + int(30 * hud_scale), tag_y)
                painter.drawLine(tag_x, tag_y, tag_x, tag_y + int(20 * hud_scale))
                painter.drawLine(
                    tag_x + tag_w - int(30 * hud_scale),
                    tag_y + tag_h,
                    tag_x + tag_w,
                    tag_y + tag_h,
                )
                painter.drawLine(
                    tag_x + tag_w,
                    tag_y + tag_h - int(20 * hud_scale),
                    tag_x + tag_w,
                    tag_y + tag_h,
                )

                painter.setFont(meta_font)
                is_selected = self.selected_track_id == track_id
                painter.setPen(
                    QColor(255, 105, 105) if is_selected else QColor(166, 204, 218)
                )
                target_caption = (
                    f"SELECTED TARGET  /  T{track_id:03d}"
                    if is_selected
                    else f"TARGET  /  T{track_id:03d}"
                )
                painter.drawText(
                    tag_x + int(12 * hud_scale),
                    tag_y + int(17 * hud_scale),
                    target_caption,
                )
                painter.setFont(title_font)
                painter.setPen(QColor(255, 255, 255))
                painter.drawText(
                    tag_x + int(12 * hud_scale),
                    tag_y + int(40 * hud_scale),
                    identity[:22],
                )
                painter.setFont(meta_font)
                painter.setPen(
                    QColor(170, 255, 225)
                    if verified
                    else QColor(255, 218, 145)
                    if plate
                    else QColor(180, 225, 238)
                )
                painter.drawText(
                    tag_x + int(12 * hud_scale), tag_y + int(57 * hud_scale), state
                )

                # Thick confidence meter with a separate high-contrast numeric readout.
                meter_x = tag_x + int(12 * hud_scale)
                meter_y = tag_y + int(64 * hud_scale)
                meter_w = max(int(70 * hud_scale), tag_w - int(66 * hud_scale))
                meter_h = max(5, int(7 * hud_scale))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(44, 65, 76))
                painter.drawRoundedRect(
                    meter_x, meter_y, meter_w, meter_h, 3 * hud_scale, 3 * hud_scale
                )
                fill_w = int(meter_w * max(0, min(100, confidence)) / 100.0)
                if fill_w > 0:
                    meter_color = (
                        QColor(89, 255, 177)
                        if confidence >= 85
                        else QColor(72, 235, 255)
                        if confidence >= 65
                        else QColor(255, 190, 76)
                    )
                    painter.setBrush(meter_color)
                    painter.drawRoundedRect(
                        meter_x, meter_y, fill_w, meter_h, 3 * hud_scale, 3 * hud_scale
                    )
                painter.setBrush(Qt.BrushStyle.NoBrush)
                confidence_font = QFont("DejaVu Sans Mono")
                confidence_font.setPixelSize(max(10, int(11 * hud_scale)))
                confidence_font.setBold(True)
                painter.setFont(confidence_font)
                painter.setPen(QColor(255, 255, 255))
                painter.drawText(
                    tag_x + tag_w - int(43 * hud_scale),
                    tag_y + int(73 * hud_scale),
                    f"{confidence:02d}%",
                )

                # Short lower data rail follows the target width.
                rail_y = min(height - 4, y2 + 15)
                painter.setPen(
                    QPen(QColor(color.red(), color.green(), color.blue(), 170), 1)
                )
                painter.drawLine(x1, rail_y, min(x2, x1 + 34), rail_y)
                painter.drawLine(max(x1, x2 - 34), rail_y, x2, rail_y)
                painter.setFont(QFont("DejaVu Sans Mono", 7, QFont.Weight.Bold))
                painter.setPen(QColor(190, 224, 232))
                detail = f"{det['type'].upper()}  {box_w}x{box_h}"
                detail_w = painter.fontMetrics().horizontalAdvance(detail)
                if detail_w + 12 < box_w:
                    painter.drawText(cx - detail_w // 2, rail_y - 3, detail)

                # Plate lock receives its own amber micro-reticle.
                plate_box = det.get("plate_bbox")
                if plate_box:
                    px1, py1, px2, py2 = [int(v) for v in plate_box]
                    if px2 > px1 and py2 > py1:
                        amber = QColor(255, 194, 78)
                        painter.setPen(QPen(QColor(255, 194, 78, 55), 5))
                        painter.drawRect(px1, py1, px2 - px1, py2 - py1)
                        painter.setPen(QPen(amber, 1.5))
                        pc = max(4, min(9, int(min(px2 - px1, py2 - py1) * 0.22)))
                        for ax, ay, sx, sy in (
                            (px1, py1, 1, 1),
                            (px2, py1, -1, 1),
                            (px1, py2, 1, -1),
                            (px2, py2, -1, -1),
                        ):
                            painter.drawLine(ax, ay, ax + sx * pc, ay)
                            painter.drawLine(ax, ay, ax, ay + sy * pc)
            painter.end()
            self.video.setPixmap(
                pixmap.scaled(
                    self.video.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        except Exception:
            return

    def select_vehicle_at(self, widget_x, widget_y):
        """Lock the vehicle whose displayed bounding rectangle was clicked."""
        pixmap = self.video.pixmap()
        if pixmap is None or pixmap.isNull():
            return

        # QLabel centers the KeepAspectRatio-scaled pixmap in its contents.
        offset_x = (self.video.width() - pixmap.width()) / 2.0
        offset_y = (self.video.height() - pixmap.height()) / 2.0
        image_x = widget_x - offset_x
        image_y = widget_y - offset_y
        if not (0 <= image_x < pixmap.width() and 0 <= image_y < pixmap.height()):
            return

        frame_width = self._last_frame_width or pixmap.width()
        frame_height = self._last_frame_height or pixmap.height()
        source_x = image_x * frame_width / max(1, pixmap.width())
        source_y = image_y * frame_height / max(1, pixmap.height())

        candidates = []
        for det in self.latest_detections:
            if det.get("type") not in VEHICLE_CLASSES:
                continue
            x1, y1, x2, y2 = det["bbox"]
            if x1 <= source_x <= x2 and y1 <= source_y <= y2:
                area = max(1, (x2 - x1) * (y2 - y1))
                candidates.append((area, det))

        if not candidates:
            self.selected_track_id = None
            self.selected_track_last_seen = False
            self.video_state.setText(
                "TARGET DESELECTED  /  CLICK A VEHICLE FRAME TO LOCK TRACK"
            )
            self.last_render_sequence = 0
            self.render_latest_frame()
            return

        _, selected = min(candidates, key=lambda item: item[0])
        self.selected_track_id = selected["track"]
        self.selected_track_last_seen = True
        plate = selected.get("plate") or "PLATE PENDING"
        self.video_state.setText(
            f"TARGET LOCKED  /  T{self.selected_track_id:03d}  /  {plate}  /  ONLY SELECTED VEHICLE DISPLAYED"
        )
        # Force an overlay refresh even when the current video frame has not changed.
        self.last_render_sequence = 0
        self.render_latest_frame()

    def on_detections(self, detections, fps):
        self.latest_detections = detections
        if self.selected_track_id is not None:
            self.selected_track_last_seen = any(
                d.get("track") == self.selected_track_id for d in detections
            )
            if not self.selected_track_last_seen:
                self.video_state.setText(
                    f"TARGET LOST  /  T{self.selected_track_id:03d}  /  WAITING FOR REACQUISITION"
                )
        vehicles = sum(1 for d in detections if d["type"] in VEHICLE_CLASSES)
        people = sum(1 for d in detections if d["type"] == "person")
        self.person_count.value_label.setText(f"{people:02d}")
        self.fps_value.value_label.setText(f"{fps:.1f}")
        self.video_state.setText(
            f"AI UPDATE  /  VEHICLES {vehicles:02d}  /  PERSONS {people:02d}  /  INFERENCE {fps:.1f} FPS"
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
        self.render_timer.stop()
        self.open_button.setEnabled(True)
        self.play_button.setEnabled(bool(self.source))
        self.pause_button.setEnabled(False)
        self.system_status.setText("SOURCE STOPPED / READY")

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
        self.render_timer.stop()
        if self.capture_worker and self.capture_worker.isRunning():
            self.capture_worker.stop()
        if self.inference_worker and self.inference_worker.isRunning():
            self.inference_worker.stop()
        super().closeEvent(event)
