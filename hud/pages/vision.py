"""Real-camera face detection, opt-in enrollment and local identification HUD."""

from datetime import datetime
import time

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from hud.simulation.face_recognition import (
    COSINE_THRESHOLD,
    DETECTOR_MODEL,
    RECOGNIZER_MODEL,
    FaceIdentityStore,
    match_embedding,
)
from hud.widgets.face_camera_view import CameraWorker
from hud.widgets.face_hologram_view import FaceHologramView
from hud.widgets.face_enrollment_dialog import FaceEnrollmentDialog


class EnrollmentProgressDialog(QDialog):
    """Application-modal HUD shown while the selected face is being enrolled."""

    def __init__(self, subject_name, track_id, target, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AEROS // IDENTITY CAPTURE")
        self.setModal(True)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setMinimumWidth(510)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.setStyleSheet("""
            QDialog { background:#04111b; color:#e9ffff; border:1px solid #54e5d8; }
            QLabel#Kicker { color:#64dcd8; font-size:9px; font-weight:900; letter-spacing:1.4px; }
            QLabel#Subject { color:#f0ffff; font-size:19px; font-weight:900; }
            QLabel#Detail { color:#9bb7c4; font-family:'DejaVu Sans Mono'; font-size:10px; }
            QLabel#Percent { color:#75fff0; font-family:'DejaVu Sans Mono'; font-size:30px; font-weight:900; }
            QProgressBar { background:#020b12; border:1px solid #285765; border-radius:4px; padding:2px; }
            QProgressBar::chunk { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #087f91,stop:0.5 #2bd5ca,stop:1 #b5fff5); border-radius:2px; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)
        kicker = QLabel("AEROS  /  SECURE BIOMETRIC ENROLLMENT")
        kicker.setObjectName("Kicker")
        layout.addWidget(kicker)
        heading = QLabel("CAPTURING SELECTED IDENTITY")
        heading.setStyleSheet(
            "color:#eaffff;font-size:15px;font-weight:900;letter-spacing:1px;"
        )
        layout.addWidget(heading)
        self.subject_label = QLabel(subject_name)
        self.subject_label.setObjectName("Subject")
        layout.addWidget(self.subject_label)
        self.track_label = QLabel(f"LOCKED TRACK  /  TRK-{track_id:03d}")
        self.track_label.setObjectName("Detail")
        layout.addWidget(self.track_label)
        self.percent_label = QLabel("00%")
        self.percent_label.setObjectName("Percent")
        self.percent_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.percent_label)
        self.progress = QProgressBar()
        self.progress.setRange(0, target)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(18)
        layout.addWidget(self.progress)
        self.count_label = QLabel(f"00  /  {target:02d} FACE SAMPLES")
        self.count_label.setObjectName("Detail")
        layout.addWidget(self.count_label)
        self.status_label = QLabel("INITIALIZING TRACK-LOCKED CAPTURE...")
        self.status_label.setObjectName("Kicker")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        note = QLabel("Keep the selected person inside the highlighted tracking frame.")
        note.setObjectName("Detail")
        note.setWordWrap(True)
        layout.addWidget(note)
        controls = QHBoxLayout()
        controls.addStretch()
        cancel = QPushButton("CANCEL ENROLLMENT")
        cancel.setStyleSheet(
            "QPushButton { color:#ff9da5;background:#25151d;border:1px solid #82434d;"
            "padding:9px 13px;font-size:9px;font-weight:900; }"
            "QPushButton:hover { background:#3a1c27;border-color:#ff8995; }"
        )
        cancel.clicked.connect(self.reject)
        controls.addWidget(cancel)
        layout.addLayout(controls)

    def set_progress(self, value, target, status):
        value = max(0, min(int(value), target))
        percent = round(value * 100 / target)
        self.progress.setValue(value)
        self.percent_label.setText(f"{percent:02d}%")
        self.count_label.setText(f"{value:02d}  /  {target:02d} FACE SAMPLES")
        self.status_label.setText(status)


class VisionPage(QWidget):
    """Modern biometric vision console backed by the actual system camera."""

    def __init__(self, store=None):
        super().__init__()
        self.setObjectName("VisionPage")
        self.store = store or FaceIdentityStore()
        self.templates = self.store.templates()
        self.worker = None
        self.enrollment_name = None
        self.enrollment_consent = None
        self.enrollment_samples = []
        self.enrollment_photo = None
        self.enrollment_target = 24
        self.selected_track_id = None
        self.enrollment_dialog = None
        self.last_enrollment_sample_at = 0.0
        self.last_event = "SYSTEM INITIALIZED"
        self.latest_observations = []
        self._auto_camera_started = False
        self.setStyleSheet("""
            QWidget#VisionPage { background:#06111b; color:#dceef4; }
            QFrame#Panel { background:#0a1924; border:1px solid #1b3544; border-radius:5px; }
            QLabel#Eyebrow { color:#7896a7; font-size:8px; font-weight:900; letter-spacing:1.5px; }
            QLabel#PanelTitle { color:#e2f7fc; font-size:11px; font-weight:900; letter-spacing:1px; }
            QLabel#Value { color:#eaffff; font-size:21px; font-weight:900; }
            QLabel#Mono { color:#72e9e7; font-family:'DejaVu Sans Mono'; font-size:9px; font-weight:800; }
            QLabel#Muted { color:#829aa8; font-size:9px; }
            QPushButton {
                background:#102633; border:1px solid #2a4c5b; border-radius:3px;
                color:#b9d0db; padding:8px 10px; font-size:8px; font-weight:900;
                letter-spacing:.8px;
            }
            QPushButton:hover { background:#153643; border-color:#62e8e2; color:#f0ffff; }
            QPushButton:disabled { color:#536b78; border-color:#1c303b; background:#0b1821; }
            QPushButton#Primary { background:#54e5d8; border-color:#75fff0; color:#06202a; }
            QPushButton#Danger { color:#ff9a9f; border-color:#74434b; background:#281921; }
            QComboBox {
                background:#0c202c; color:#dff7fa; border:1px solid #315363;
                padding:7px; border-radius:3px; font-size:9px;
            }
            QListWidget {
                background:#07141e; color:#b8d0da; border:1px solid #1d3947;
                outline:0; font-size:9px;
            }
            QListWidget::item { padding:9px 6px; border-bottom:1px solid #172d39; }
            QListWidget::item:selected { background:#123540; color:#edffff; border-left:2px solid #60eee4; }
            QSlider::groove:horizontal { height:3px; background:#29424f; }
            QSlider::handle:horizontal {
                width:12px; margin:-5px 0; border-radius:6px;
                background:#65ece5; border:1px solid #d0ffff;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(17, 13, 17, 14)
        root.setSpacing(10)

        header = QHBoxLayout()
        brand = QVBoxLayout()
        brand.setSpacing(2)
        title = QLabel("AEROS  /  FACE INTELLIGENCE")
        title.setStyleSheet(
            "color:#eafaff;font-size:17px;font-weight:900;letter-spacing:2px;"
        )
        subtitle = QLabel(
            "LIVE OPTICS  •  FACE DETECTION  /  OPT-IN ENROLLMENT  /  LOCAL IDENTIFICATION"
        )
        subtitle.setObjectName("Eyebrow")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        header.addLayout(brand)
        header.addStretch()
        self.camera_pill = self._pill("CAMERA STANDBY", "#ffbf69")
        header.addWidget(self.camera_pill)
        self.model_pill = self._pill("AI MODEL CHECK", "#ffbf69")
        header.addWidget(self.model_pill)
        root.addLayout(header)

        # Main control ribbon.
        controls = self._panel()
        control_row = QHBoxLayout(controls)
        control_row.setContentsMargins(10, 8, 10, 8)
        control_row.setSpacing(8)
        control_row.addWidget(self._eyebrow("OPTICAL INPUT"))
        self.camera_select = QComboBox()
        for index in range(6):
            self.camera_select.addItem(f"CAMERA DEVICE {index:02d}", index)
        self.camera_select.setFixedWidth(155)
        control_row.addWidget(self.camera_select)
        self.start_button = QPushButton("▶  START LIVE CAMERA")
        self.start_button.setObjectName("Primary")
        self.start_button.clicked.connect(self.start_camera)
        control_row.addWidget(self.start_button)
        self.stop_button = QPushButton("■  STOP")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_camera)
        control_row.addWidget(self.stop_button)
        control_row.addStretch()
        self.enroll_button = QPushButton("＋  ENROLL FACE")
        self.enroll_button.setEnabled(False)
        self.enroll_button.clicked.connect(self.begin_enrollment)
        control_row.addWidget(self.enroll_button)
        self.delete_button = QPushButton("⌫  DELETE SUBJECT")
        self.delete_button.setObjectName("Danger")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self.delete_subject)
        control_row.addWidget(self.delete_button)
        root.addWidget(controls)

        metrics = QHBoxLayout()
        metrics.setSpacing(8)
        self.metric_faces = self._metric("FACES DETECTED", "00", "LIVE FRAME")
        self.metric_tracks = self._metric("ACTIVE TRACKS", "00", "TEMPORAL IDs")
        self.metric_registered = self._metric(
            "ENROLLED SUBJECTS", f"{len(self.templates):02d}", "LOCAL DATABASE"
        )
        self.metric_fps = self._metric("CAMERA RATE", "--", "FRAMES / SEC")
        for metric in (
            self.metric_faces,
            self.metric_tracks,
            self.metric_registered,
            self.metric_fps,
        ):
            metrics.addWidget(metric, 1)
        root.addLayout(metrics)

        body = QHBoxLayout()
        body.setSpacing(9)
        root.addLayout(body, 1)

        left = self._panel()
        left.setFixedWidth(242)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(9)
        left_layout.addWidget(self._eyebrow("01  /  REGISTERED IDENTITIES"))
        left_layout.addWidget(self._heading("LOCAL SUBJECT DATABASE"))
        self.subjects = QListWidget()
        self.subjects.currentItemChanged.connect(self.subject_selected)
        left_layout.addWidget(self.subjects, 1)
        left_layout.addWidget(self._eyebrow("MATCH SENSITIVITY"))
        threshold_row = QHBoxLayout()
        self.threshold_label = QLabel(f"{COSINE_THRESHOLD:.2f}")
        self.threshold_label.setObjectName("Mono")
        threshold_row.addWidget(QLabel("Cosine similarity"))
        threshold_row.addStretch()
        threshold_row.addWidget(self.threshold_label)
        left_layout.addLayout(threshold_row)
        self.threshold = QSlider(Qt.Orientation.Horizontal)
        self.threshold.setRange(30, 70)
        self.threshold.setValue(int(COSINE_THRESHOLD * 100))
        self.threshold.valueChanged.connect(self.set_threshold)
        left_layout.addWidget(self.threshold)
        self.db_note = QLabel("LOCAL ONLY  /  RAW FRAMES NOT STORED")
        self.db_note.setObjectName("Muted")
        self.db_note.setWordWrap(True)
        left_layout.addWidget(self.db_note)
        body.addWidget(left)

        center = QVBoxLayout()
        center.setSpacing(7)
        view_header = QHBoxLayout()
        view_header.addWidget(self._eyebrow("02  /  LIVE BIOMETRIC OPTICS"))
        view_header.addStretch()
        self.view_state = QLabel("WAITING FOR CAMERA INPUT")
        self.view_state.setObjectName("Mono")
        view_header.addWidget(self.view_state)
        center.addLayout(view_header)
        self.view = FaceHologramView()
        self.view.camera_view.track_selected.connect(self.on_track_selected)
        center.addWidget(self.view, 1)
        view_tools = QHBoxLayout()
        self.scan_toggle = QPushButton("SCAN LINE  /  ON")
        self.scan_toggle.setCheckable(True)
        self.scan_toggle.setChecked(True)
        self.scan_toggle.toggled.connect(self.toggle_scan)
        view_tools.addWidget(self.scan_toggle)
        self.landmark_toggle = QPushButton("5-POINT LANDMARKS  /  ON")
        self.landmark_toggle.setCheckable(True)
        self.landmark_toggle.setChecked(True)
        self.landmark_toggle.toggled.connect(self.toggle_landmarks)
        view_tools.addWidget(self.landmark_toggle)
        self.clear_event = QLabel("CAMERA FEED IS NOT RECORDED")
        self.clear_event.setObjectName("Muted")
        view_tools.addWidget(self.clear_event)
        view_tools.addStretch()
        center.addLayout(view_tools)
        body.addLayout(center, 1)

        right = self._panel()
        right.setFixedWidth(280)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(13, 12, 13, 12)
        right_layout.setSpacing(10)
        right_layout.addWidget(self._eyebrow("03  /  IDENTIFICATION RESULT"))
        self.identity_name = QLabel("NO SUBJECT LOCK")
        self.identity_name.setWordWrap(True)
        self.identity_name.setStyleSheet(
            "color:#effcff;font-size:15px;font-weight:900;"
        )
        right_layout.addWidget(self.identity_name)
        self.identity_id = QLabel("TRACK ID  /  --")
        self.identity_id.setObjectName("Mono")
        right_layout.addWidget(self.identity_id)
        right_layout.addWidget(self._eyebrow("SUBJECT PORTRAIT  /  LOCAL RECORD"))
        self.portrait = QLabel("NO STORED PORTRAIT")
        self.portrait.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.portrait.setFixedSize(244, 164)
        self.portrait.setWordWrap(True)
        self.portrait.setStyleSheet(
            "color:#8eacb9;background:#071722;border:1px dashed #35616d;"
            "border-radius:4px;font-family:'DejaVu Sans Mono';font-size:9px;"
            "font-weight:800;padding:10px;"
        )
        right_layout.addWidget(self.portrait, 0, Qt.AlignmentFlag.AlignHCenter)
        self.identity_state = self._pill("SEARCHING", "#7f9baa")
        right_layout.addWidget(self.identity_state, 0, Qt.AlignmentFlag.AlignLeft)
        right_layout.addWidget(self._separator())
        right_layout.addWidget(self._eyebrow("MATCH ANALYSIS"))
        self.match_value = QLabel("--")
        self.match_value.setObjectName("Value")
        right_layout.addWidget(self.match_value)
        self.match_note = QLabel("COSINE SIMILARITY")
        self.match_note.setObjectName("Muted")
        right_layout.addWidget(self.match_note)
        right_layout.addWidget(self._separator())
        right_layout.addWidget(self._eyebrow("TRACK TELEMETRY"))
        self.telemetry = QLabel(
            "DETECTION     --\nIDENTITY      --\nTRACK STATE   IDLE\nLAST UPDATE   --"
        )
        self.telemetry.setObjectName("Mono")
        self.telemetry.setMinimumHeight(105)
        right_layout.addWidget(self.telemetry)
        right_layout.addStretch()
        right_layout.addWidget(self._separator())
        right_layout.addWidget(self._eyebrow("ENROLLMENT CAPTURE"))
        progress_head = QHBoxLayout()
        self.enrollment_count_label = QLabel(f"00 / {self.enrollment_target:02d}")
        self.enrollment_count_label.setStyleSheet(
            "color:#eaffff;font-family:'DejaVu Sans Mono';font-size:19px;font-weight:900;"
        )
        self.enrollment_percent_label = QLabel("0%")
        self.enrollment_percent_label.setStyleSheet(
            "color:#63eee2;font-family:'DejaVu Sans Mono';font-size:15px;font-weight:900;"
        )
        progress_head.addWidget(self.enrollment_count_label)
        progress_head.addStretch()
        progress_head.addWidget(self.enrollment_percent_label)
        right_layout.addLayout(progress_head)
        self.enrollment_progress = QProgressBar()
        self.enrollment_progress.setRange(0, self.enrollment_target)
        self.enrollment_progress.setValue(0)
        self.enrollment_progress.setTextVisible(False)
        self.enrollment_progress.setFixedHeight(11)
        self.enrollment_progress.setStyleSheet("""
            QProgressBar {
                background:#020d15;
                border:1px solid #315765;
                border-radius:3px;
                padding:1px;
            }
            QProgressBar::chunk {
                background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #087f91, stop:0.45 #25c9c5, stop:1 #b1fff3);
                border-radius:2px;
            }
        """)
        right_layout.addWidget(self.enrollment_progress)
        self.enrollment_status = QLabel("READY — WAITING FOR ENROLLMENT")
        self.enrollment_status.setWordWrap(True)
        self.enrollment_status.setStyleSheet(
            "color:#ffca7c;font-size:9px;font-weight:800;"
        )
        right_layout.addWidget(self.enrollment_status)
        body.addWidget(right)

        event_panel = self._panel()
        event_row = QHBoxLayout(event_panel)
        event_row.setContentsMargins(12, 8, 12, 8)
        event_row.addWidget(self._eyebrow("SYSTEM EVENT"))
        self.event_label = QLabel(
            "VISION HUD ACTIVE — LIVE CAMERA STARTS AUTOMATICALLY"
        )
        self.event_label.setStyleSheet(
            "color:#a4bdc9;font-family:'DejaVu Sans Mono';font-size:8px;"
        )
        event_row.addWidget(self.event_label, 1)
        self.privacy_pill = self._pill("LOCAL PROCESSING", "#55dfc6")
        event_row.addWidget(self.privacy_pill)
        root.addWidget(event_panel)

        self.refresh_subjects()
        models_ready = DETECTOR_MODEL.is_file() and RECOGNIZER_MODEL.is_file()
        self.model_pill.setText(
            "AI MODELS READY" if models_ready else "AI MODELS MISSING"
        )
        self.model_pill.setStyleSheet(
            self._pill_style("#55dfc6" if models_ready else "#ffbf69")
        )

    @staticmethod
    def _panel():
        frame = QFrame()
        frame.setObjectName("Panel")
        return frame

    @staticmethod
    def _eyebrow(text):
        label = QLabel(text)
        label.setObjectName("Eyebrow")
        return label

    @staticmethod
    def _heading(text):
        label = QLabel(text)
        label.setObjectName("PanelTitle")
        return label

    @staticmethod
    def _separator():
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color:#1a3442;background:#1a3442;max-height:1px;")
        return line

    @staticmethod
    def _pill_style(color):
        return (
            f"color:{color};background:#102b32;border:1px solid {color};"
            "border-radius:3px;padding:5px 8px;font-size:8px;font-weight:900;"
        )

    def _pill(self, text, color):
        label = QLabel(text)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(self._pill_style(color))
        return label

    def _metric(self, label, value, unit):
        frame = self._panel()
        frame.setMinimumHeight(70)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(11, 8, 11, 7)
        layout.setSpacing(2)
        caption = self._eyebrow(label)
        number = QLabel(value)
        number.setObjectName("Value")
        footer = QLabel(unit)
        footer.setObjectName("Muted")
        layout.addWidget(caption)
        layout.addWidget(number)
        layout.addWidget(footer)
        frame.value_label = number
        return frame

    def _set_metric(self, metric, value):
        metric.value_label.setText(str(value))

    def refresh_subjects(self):
        selected_id = None
        if self.subjects.currentItem():
            selected_id = self.subjects.currentItem().data(Qt.ItemDataRole.UserRole)
        self.subjects.blockSignals(True)
        self.subjects.clear()
        for identity in self.store.list_identities():
            item = QListWidgetItem(
                f"{identity['display_name']}\nSUBJECT ID  /  {identity['identity_id']:04d}"
            )
            item.setData(Qt.ItemDataRole.UserRole, identity["identity_id"])
            self.subjects.addItem(item)
            if identity["identity_id"] == selected_id:
                self.subjects.setCurrentItem(item)
        self.subjects.blockSignals(False)
        self.templates = self.store.templates()
        self._set_metric(self.metric_registered, f"{len(self.templates):02d}")
        self.delete_button.setEnabled(self.subjects.currentItem() is not None)
        self._show_selected_portrait()

    def _show_selected_portrait(self):
        item = self.subjects.currentItem()
        self._show_portrait(item.data(Qt.ItemDataRole.UserRole) if item else None)

    def _show_portrait(self, identity_id):
        if identity_id is None:
            self.portrait.setPixmap(QPixmap())
            self.portrait.setText(
                "◈  SUBJECT PROFILE\n\nNO PERSON SELECTED\n"
                "Select a face tracking frame or a database record."
            )
            self.portrait.setStyleSheet(
                "color:#8eacb9;background:#071722;border:1px dashed #35616d;"
                "border-radius:4px;font-family:'DejaVu Sans Mono';font-size:9px;"
                "font-weight:800;padding:10px;"
            )
            return
        photo = self.store.portrait(identity_id)
        if not photo:
            self.portrait.setPixmap(QPixmap())
            self.portrait.setText(
                "◈  REGISTERED SUBJECT\n\nPORTRAIT NOT AVAILABLE\n"
                "This record has no saved photo."
            )
            return
        pixmap = QPixmap()
        if not pixmap.loadFromData(photo, "JPEG"):
            self.portrait.setPixmap(QPixmap())
            self.portrait.setText("PORTRAIT UNAVAILABLE")
            return
        self.portrait.setText("")
        self.portrait.setStyleSheet(
            "background:#06131d;border:1px solid #2c6570;border-radius:4px;"
        )
        self.portrait.setPixmap(
            pixmap.scaled(
                self.portrait.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def start_camera(self):
        if self.worker and self.worker.isRunning():
            return
        self.worker = CameraWorker(self.camera_select.currentData(), self)
        self.worker.frame_ready.connect(self.on_frame)
        self.worker.status_changed.connect(self.on_camera_status)
        self.worker.failed.connect(self.on_camera_error)
        self.worker.start()
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.enroll_button.setEnabled(self.selected_track_id is not None)
        self.view_state.setText("CLICK A FACE TRACKING BOX TO SELECT")

    def stop_camera(self):
        if self.worker:
            self.worker.stop()
            self.worker = None
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.enroll_button.setEnabled(False)
        self.selected_track_id = None
        self.view.camera_view.selected_track_id = None
        self.view.camera_view.update()
        self.view_state.setText("CAMERA STOPPED")
        self.view.set_status("CAMERA OFFLINE")
        self.camera_pill.setText("CAMERA STANDBY")
        self.camera_pill.setStyleSheet(self._pill_style("#ffbf69"))
        self._event("LIVE CAMERA STOPPED")

    def on_camera_status(self, status, detail):
        self.camera_pill.setText(status)
        self.camera_pill.setStyleSheet(self._pill_style("#55dfc6"))
        self.view.set_status(status)
        self.view_state.setText(detail)
        self._event(status)

    def on_camera_error(self, message):
        if self.enrollment_dialog:
            self.enrollment_dialog.reject()
        self.stop_camera()
        self.camera_pill.setText("CAMERA / MODEL ERROR")
        self.camera_pill.setStyleSheet(self._pill_style("#ff7583"))
        self.view.set_status("CAMERA / MODEL ERROR")
        self.view_state.setText("INPUT UNAVAILABLE")
        self._event(message)
        QMessageBox.warning(self, "Face vision unavailable", message)

    def on_frame(self, image, observations, fps):
        self.latest_observations = observations
        identified = []
        for observation in observations:
            result = match_embedding(
                observation["embedding"], self.templates, self.threshold.value() / 100.0
            )
            if result:
                identity_id, name, similarity = result
                observation["identity"] = identity_id
                observation["label"] = name
                observation["similarity"] = similarity
            else:
                observation["identity"] = None
                observation["label"] = "UNKNOWN"
                observation["similarity"] = None
            identified.append(observation)

        if self.enrollment_name:
            candidate = next(
                (
                    item
                    for item in observations
                    if item.get("track_id") == self.selected_track_id
                ),
                None,
            )
            if candidate is None:
                message = (
                    f"TRACK TRK-{self.selected_track_id:03d} NOT VISIBLE — "
                    "HOLD POSITION TO RESUME"
                )
            else:
                _, _, width, height = candidate["bbox"]
                quality_ok = (
                    candidate["detection"] >= 0.85 and width >= 100 and height >= 100
                )
                now = time.monotonic()
                if quality_ok and now - self.last_enrollment_sample_at >= 0.20:
                    self.enrollment_samples.append(candidate["embedding"])
                    x, y, crop_width, crop_height = candidate["bbox"]
                    face_crop = image.copy(x, y, crop_width, crop_height)
                    encoded = QByteArray()
                    buffer = QBuffer(encoded)
                    if buffer.open(QIODevice.OpenModeFlag.WriteOnly):
                        if face_crop.save(buffer, "JPEG", 92):
                            self.enrollment_photo = bytes(encoded)
                        buffer.close()
                    self.last_enrollment_sample_at = now
                count = len(self.enrollment_samples)
                self._set_enrollment_progress(count)
                message = (
                    "MOVE CLOSER / CENTER FACE / IMPROVE LIGHTING"
                    if not quality_ok
                    else f"TRACK LOCKED  /  CAPTURING {count:02d} OF {self.enrollment_target}"
                )
            self.enrollment_status.setText(message)
            if self.enrollment_dialog:
                self.enrollment_dialog.set_progress(
                    len(self.enrollment_samples), self.enrollment_target, message
                )
            if len(self.enrollment_samples) >= self.enrollment_target:
                self._complete_enrollment()

        if identified:
            primary = next(
                (
                    item
                    for item in identified
                    if item.get("track_id") == self.selected_track_id
                ),
                None,
            )
            if primary is None:
                primary = max(
                    identified, key=lambda item: item["bbox"][2] * item["bbox"][3]
                )
            if self.selected_track_id is None:
                self._display_observation(primary, selected=False)
        else:
            self.identity_name.setText("NO FACE DETECTED")
            self.identity_id.setText("TRACK ID  /  --")
            self.identity_state.setText("SCANNING")
            self.identity_state.setStyleSheet(self._pill_style("#7f9baa"))
            self.match_value.setText("--")
            self.match_note.setText("WAITING FOR FACE")
            self.telemetry.setText(
                f"DETECTION     --\nIDENTITY      --\nTRACK STATE   SEARCHING\n"
                f"LAST UPDATE   {datetime.now():%H:%M:%S}"
            )
            if self.selected_track_id is None:
                self._show_portrait(None)

        if self.selected_track_id is not None:
            selected_observation = next(
                (
                    item
                    for item in identified
                    if item.get("track_id") == self.selected_track_id
                ),
                None,
            )
            if selected_observation is not None and not self.enrollment_name:
                self._display_observation(selected_observation, selected=True)

        self.view.set_frame(image, identified, fps)
        self._set_metric(self.metric_faces, f"{len(observations):02d}")
        self._set_metric(
            self.metric_tracks,
            f"{len({item['track_id'] for item in observations}):02d}",
        )
        self._set_metric(self.metric_fps, f"{fps:04.1f}")

    def _display_observation(self, observation, selected=True):
        track_id = int(observation["track_id"])
        if observation.get("identity"):
            self.identity_id.setText(
                f"SUBJECT ID  /  {int(observation['identity']):04d}  •  TRK-{track_id:03d}"
            )
            self.identity_name.setText(observation["label"])
            self.identity_state.setText("REGISTERED  /  VERIFIED MATCH")
            self.identity_state.setStyleSheet(self._pill_style("#55dfc6"))
            self.match_value.setText(f"{observation['similarity'] * 100:.1f}%")
            self.match_note.setText("COSINE SIMILARITY  /  LOCAL TEMPLATE")
            state = "REGISTERED"
            self._show_portrait(observation["identity"])
        else:
            self.identity_id.setText(f"TRACK ID  /  TRK-{track_id:03d}")
            self.identity_name.setText("UNREGISTERED PERSON")
            self.identity_state.setText("NOT IN DATABASE")
            self.identity_state.setStyleSheet(self._pill_style("#ffbf69"))
            self.match_value.setText("NO MATCH")
            self.match_note.setText("SELECTED FACE IS NOT REGISTERED")
            state = "UNREGISTERED"
            self._show_portrait(None)
        self.telemetry.setText(
            f"DETECTION     {observation['detection'] * 100:05.1f}%\n"
            f"IDENTITY      {state}\n"
            f"TRACK STATE   {'LOCKED' if selected else 'ACTIVE'} / TRK-{track_id:03d}\n"
            f"LAST UPDATE   {datetime.now():%H:%M:%S}"
        )

    def on_track_selected(self, track_id):
        self.selected_track_id = None if track_id < 0 else int(track_id)
        self.view.camera_view.selected_track_id = self.selected_track_id
        self.view.camera_view.update()
        active = bool(self.worker and self.worker.isRunning())
        if self.selected_track_id is None:
            self.view_state.setText("NO FACE TRACK SELECTED")
            self.enrollment_status.setText("SELECT A FACE BOX TO IDENTIFY")
            self.identity_name.setText("NO SUBJECT LOCK")
            self.identity_id.setText("TRACK ID  /  --")
            self.identity_state.setText("SEARCHING")
            self.identity_state.setStyleSheet(self._pill_style("#7f9baa"))
            self.match_value.setText("--")
            self.match_note.setText("SELECT A TRACKING FRAME")
            self.telemetry.setText(
                "DETECTION     --\nIDENTITY      --\nTRACK STATE   IDLE"
            )
            self._show_portrait(None)
            self.enroll_button.setEnabled(False)
            return

        selected = next(
            (
                item
                for item in self.latest_observations
                if int(item.get("track_id", -1)) == self.selected_track_id
            ),
            None,
        )
        self.view_state.setText(f"TARGET LOCK  /  TRK-{self.selected_track_id:03d}")
        if selected is None:
            self.identity_name.setText("TRACK REACQUIRING")
            self.identity_id.setText(f"TRACK ID  /  TRK-{self.selected_track_id:03d}")
            self.identity_state.setText("SIGNAL LOST")
            self.identity_state.setStyleSheet(self._pill_style("#ffbf69"))
            self.enrollment_status.setText("WAITING FOR SELECTED TRACK")
            self.enroll_button.setEnabled(False)
            return

        self._display_observation(selected, selected=True)
        if selected.get("identity"):
            self.enrollment_status.setText(
                f"REGISTERED PROFILE LOADED  /  {selected['label']}"
            )
            self.enroll_button.setEnabled(False)
            self._event(f"REGISTERED IDENTITY SELECTED: {selected['label']}")
        else:
            self.enrollment_status.setText(
                "UNREGISTERED PERSON  /  ENROLLMENT REQUIRED"
            )
            self.enroll_button.setEnabled(active)
            self._event(
                f"UNREGISTERED TRACK SELECTED: TRK-{self.selected_track_id:03d}"
            )
            if active:
                QTimer.singleShot(0, self.begin_enrollment)

    def begin_enrollment(self):
        if not self.worker or not self.worker.isRunning():
            return
        if self.selected_track_id is None:
            QMessageBox.information(
                self,
                "Select a face",
                "Click the tracking rectangle around the person to enroll.",
            )
            return
        selected_track_id = self.selected_track_id
        selected_observation = next(
            (
                item
                for item in self.latest_observations
                if int(item.get("track_id", -1)) == selected_track_id
            ),
            None,
        )
        if selected_observation and selected_observation.get("identity"):
            self._display_observation(selected_observation, selected=True)
            self.enrollment_status.setText(
                f"ALREADY REGISTERED  /  {selected_observation['label']}"
            )
            self.enroll_button.setEnabled(False)
            return
        dialog = FaceEnrollmentDialog(self)
        if dialog.exec() != 1:
            return
        name, consent_record = dialog.values()
        if not name or not consent_record or consent_record.get("granted") is not True:
            QMessageBox.information(
                self,
                "Enrollment not started",
                "The enrolled person must provide explicit consent.",
            )
            return
        self.enrollment_name = name
        self.enrollment_consent = consent_record
        self.enrollment_samples = []
        self.enrollment_photo = None
        self.last_enrollment_sample_at = 0.0
        self._set_enrollment_progress(0)
        self.enroll_button.setEnabled(False)
        self.enrollment_status.setText(
            f"LOCKED TO TRK-{selected_track_id:03d}  /  WAITING FOR FACE SAMPLES"
        )
        self._event(
            f"CONSENTED ENROLLMENT STARTED: {name} / TRK-{selected_track_id:03d}"
        )
        self.enrollment_dialog = EnrollmentProgressDialog(
            name, selected_track_id, self.enrollment_target, self
        )
        enrollment_result = self.enrollment_dialog.exec()
        if enrollment_result != QDialog.DialogCode.Accepted:
            self.enrollment_status.setText("ENROLLMENT CANCELLED  /  NO RECORD SAVED")
            self._event(f"ENROLLMENT CANCELLED: {name}")
        self.enrollment_dialog = None
        self.enrollment_name = None
        self.enrollment_consent = None
        self.enrollment_samples = []
        self.enrollment_photo = None
        selected_observation = next(
            (
                item
                for item in self.latest_observations
                if int(item.get("track_id", -1)) == self.selected_track_id
            ),
            None,
        )
        self.enroll_button.setEnabled(
            bool(
                self.worker
                and self.worker.isRunning()
                and selected_observation
                and not selected_observation.get("identity")
            )
        )

    def _complete_enrollment(self):
        try:
            sample_count = len(self.enrollment_samples)
            dimensions = len(self.enrollment_samples[0])
            average = [
                sum(sample[index] for sample in self.enrollment_samples) / sample_count
                for index in range(dimensions)
            ]
            self.store.enroll(
                self.enrollment_name,
                average,
                self.enrollment_consent,
                portrait_jpeg=self.enrollment_photo,
            )
            enrolled_name = self.enrollment_name
            self.templates = self.store.templates()
            self.refresh_subjects()
            self._set_enrollment_progress(self.enrollment_target)
            self.enrollment_status.setText(f"ENROLLMENT COMPLETE  /  {enrolled_name}")
            self._event(f"LOCAL FACE TEMPLATE ENROLLED: {enrolled_name}")
            if self.enrollment_dialog:
                self.enrollment_dialog.set_progress(
                    self.enrollment_target,
                    self.enrollment_target,
                    f"IDENTITY SAVED SUCCESSFULLY  /  {enrolled_name.upper()}",
                )
                self.enrollment_dialog.accept()
        except Exception as exc:
            QMessageBox.warning(self, "Enrollment failed", str(exc))
            self.enrollment_status.setText("ENROLLMENT FAILED")
            self._set_enrollment_progress(0)
            if self.enrollment_dialog:
                self.enrollment_dialog.reject()
        finally:
            self.enrollment_name = None
            self.enrollment_consent = None
            self.enrollment_samples = []
            self.enrollment_photo = None
            self.enroll_button.setEnabled(bool(self.worker and self.worker.isRunning()))

    def _set_enrollment_progress(self, value):
        value = max(0, min(int(value), self.enrollment_target))
        percent = round(value * 100 / self.enrollment_target)
        self.enrollment_progress.setValue(value)
        if self.enrollment_dialog:
            self.enrollment_dialog.set_progress(
                value, self.enrollment_target, self.enrollment_status.text()
            )
        self.enrollment_count_label.setText(
            f"{value:02d} / {self.enrollment_target:02d}"
        )
        self.enrollment_percent_label.setText(f"{percent:02d}%")

    def subject_selected(self, current, previous):
        self.delete_button.setEnabled(current is not None)
        self._show_selected_portrait()

    def delete_subject(self):
        item = self.subjects.currentItem()
        if not item:
            return
        identity_id = item.data(Qt.ItemDataRole.UserRole)
        name = item.text().splitlines()[0]
        answer = QMessageBox.question(
            self,
            "Delete enrolled face",
            f"Delete the local face template and stored portrait for {name}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.store.delete(identity_id)
        self.refresh_subjects()
        self._event(f"LOCAL TEMPLATE DELETED: {name}")

    def set_threshold(self, value):
        self.threshold_label.setText(f"{value / 100.0:.2f}")

    def toggle_scan(self, enabled):
        self.view.camera_view.scan_enabled = enabled
        self.scan_toggle.setText("SCAN LINE  /  " + ("ON" if enabled else "OFF"))
        self.view.update()

    def toggle_landmarks(self, enabled):
        self.view.camera_view.landmarks_enabled = enabled
        self.landmark_toggle.setText(
            "5-POINT LANDMARKS  /  " + ("ON" if enabled else "OFF")
        )
        self.view.update()

    def _event(self, message):
        self.last_event = str(message)
        self.event_label.setText(f"{datetime.now():%H:%M:%S}  /  {self.last_event}")

    def showEvent(self, event):
        super().showEvent(event)
        if not self._auto_camera_started:
            self._auto_camera_started = True
            QTimer.singleShot(450, self.start_camera)

    def closeEvent(self, event):
        self.stop_camera()
        super().closeEvent(event)

    def hideEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.stop_camera()
        self._auto_camera_started = False
        super().hideEvent(event)
