"""Modern face recognition and tracking HUD workspace.

The current visual feed is intentionally synthetic. It does not claim to perform
biometric identification or to connect to a physical camera.
"""

from math import sin
from PySide6.QtCore import Qt, QPointF, QTimer, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from hud.widgets.face_hud_components import (
    AMBER,
    CYAN,
    MINT,
    ConfidenceBar,
    FaceViewport,
    HudMetric,
    StatusPill,
)


MODES = (
    "FACE DETECTION",
    "IDENTITY MATCH",
    "LIVE TRACKING",
    "SUBJECT SEARCH",
)

# Demo subjects are explicitly marked as synthetic/enrollment examples.
FACES = [
    ("F-001", "SUBJECT ALPHA", 98, "ENROLLED", "ACTIVE"),
    ("F-002", "SUBJECT BRAVO", 93, "ENROLLED", "ACTIVE"),
    ("F-003", "UNKNOWN SUBJECT", 71, "UNENROLLED", "REVIEW"),
    ("F-004", "SUBJECT DELTA", 86, "ENROLLED", "RECENT"),
]


class Monitor(FaceViewport):
    picked = Signal(str)

    def __init__(self):
        super().__init__()
        self.items = []
        self.active = None
        self.path = []

    def mousePressEvent(self, event):
        if self.active:
            self.picked.emit(self.active[0])
        super().mousePressEvent(event)


class VisionPage(QWidget):
    """Face-analysis workspace with camera canvas, subject details and event rail."""

    def __init__(self):
        super().__init__()
        self.setObjectName("VisionPage")
        self.setStyleSheet("""
            QWidget#VisionPage { background:#07111b; color:#d9eaf2; }
            QFrame#VisionPanel {
                background:#0b1924; border:1px solid #1b3544; border-radius:5px;
            }
            QFrame#VisionPanel[accent="true"] { border-top:2px solid #54e8ef; }
            QLabel#Eyebrow {
                color:#7290a2; font-size:8px; font-weight:900; letter-spacing:1.7px;
            }
            QLabel#PanelTitle {
                color:#e1f4fa; font-size:11px; font-weight:900; letter-spacing:1.2px;
            }
            QLabel#Muted { color:#7894a5; font-size:9px; }
            QLabel#BrightValue {
                color:#e9fbff; font-size:21px; font-weight:800;
            }
            QLabel#MonoValue {
                color:#72e9ed; font-family:'DejaVu Sans Mono'; font-size:10px;
                font-weight:800;
            }
            QPushButton {
                background:#102331; border:1px solid #294756; border-radius:3px;
                color:#a9c1cd; padding:8px 10px; font-size:8px; font-weight:900;
                letter-spacing:1px;
            }
            QPushButton:hover { border-color:#58e7ed; color:#e8fcff; background:#15313d; }
            QPushButton:checked {
                color:#71f4ed; background:#10343b; border:1px solid #3cb8b9;
            }
            QPushButton#PrimaryAction {
                color:#06171c; background:#57e6dc; border:1px solid #57e6dc;
            }
            QPushButton#PrimaryAction:hover { background:#8afff2; }
            QPushButton#PauseButton {
                color:#ffc66f; border-color:#6a5230; background:#2b2419;
            }
            QComboBox {
                color:#d6e9f0; background:#102330; border:1px solid #294756;
                padding:7px; border-radius:3px; font-size:9px;
            }
            QListWidget {
                background:#08151f; border:1px solid #1c3543; border-radius:3px;
                outline:0; color:#9bb3c0; font-size:9px;
            }
            QListWidget::item { padding:10px 8px; border-bottom:1px solid #142a36; }
            QListWidget::item:selected {
                color:#eaffff; background:#123541; border-left:2px solid #5ce9e7;
            }
            QSlider::groove:horizontal { height:3px; background:#29404d; }
            QSlider::handle:horizontal {
                width:12px; margin:-5px 0; border-radius:6px;
                background:#63e9e7; border:1px solid #b9ffff;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 15)
        root.setSpacing(11)

        # Command header.
        header = QHBoxLayout()
        header.setSpacing(12)
        brand = QVBoxLayout()
        brand.setSpacing(2)
        title = QLabel("AEROS  /  BIOMETRIC VISION")
        title.setStyleSheet(
            "color:#e8f8ff;font-size:17px;font-weight:900;letter-spacing:2px;"
        )
        subtitle = QLabel("FACE ANALYSIS  •  DETECTION / MATCHING / TRACK MANAGEMENT")
        subtitle.setObjectName("Eyebrow")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        header.addLayout(brand)
        header.addStretch(1)
        self.system_state = StatusPill("●  SYSTEM READY", MINT)
        header.addWidget(self.system_state)
        self.source_state = StatusPill("DEMO SOURCE", AMBER)
        header.addWidget(self.source_state)
        self.pause = QPushButton("Ⅱ  PAUSE")
        self.pause.setObjectName("PauseButton")
        self.pause.setCheckable(True)
        self.pause.toggled.connect(self.toggle)
        header.addWidget(self.pause)
        root.addLayout(header)

        # Mode rail.
        mode_frame = QFrame()
        mode_frame.setObjectName("VisionPanel")
        mode_layout = QHBoxLayout(mode_frame)
        mode_layout.setContentsMargins(9, 7, 9, 7)
        mode_layout.setSpacing(7)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for index, name in enumerate(MODES):
            button = QPushButton(f"{index + 1:02d}  /  {name}")
            button.setCheckable(True)
            button.setMinimumHeight(35)
            self.group.addButton(button, index)
            mode_layout.addWidget(button, 1)
        self.group.idClicked.connect(self.change)
        root.addWidget(mode_frame)

        # KPI row.
        metrics = QHBoxLayout()
        metrics.setSpacing(9)
        self.metric_faces = HudMetric("Faces in view", "01", "SUBJECTS", CYAN)
        self.metric_track = HudMetric("Active track", "F-001", "LOCK ACQUIRED", MINT)
        self.metric_match = HudMetric("Best match", "98.4", "CONFIDENCE %", CYAN)
        self.metric_fps = HudMetric("Processing", "30", "FPS • DEMO", AMBER)
        for metric in (
            self.metric_faces,
            self.metric_track,
            self.metric_match,
            self.metric_fps,
        ):
            metrics.addWidget(metric, 1)
        root.addLayout(metrics)

        # Main three-column workspace.
        body = QHBoxLayout()
        body.setSpacing(10)
        root.addLayout(body, 1)

        self.left_panel = self._panel()
        self.left_panel.setFixedWidth(244)
        left = QVBoxLayout(self.left_panel)
        left.setContentsMargins(13, 13, 13, 13)
        left.setSpacing(9)
        left.addWidget(self._eyebrow("01  /  INPUT & SUBJECTS"))
        left.addWidget(self._heading("CAMERA CHANNEL"))
        camera_row = QHBoxLayout()
        camera_label = QLabel("CAM-01  /  FRONT OPTIC")
        camera_label.setObjectName("MonoValue")
        self.camera_status = StatusPill("ONLINE", MINT)
        camera_row.addWidget(camera_label, 1)
        camera_row.addWidget(self.camera_status)
        left.addLayout(camera_row)
        self.camera_info = QLabel("1920 × 1080  •  30 FPS\nSOURCE: SYNTHETIC TEST FEED")
        self.camera_info.setObjectName("Muted")
        left.addWidget(self.camera_info)
        left.addWidget(self._separator())
        left.addWidget(self._eyebrow("DETECTION FILTER"))
        self.kind = QComboBox()
        self.kind.addItems(["All subjects", "Enrolled only", "Unknown only"])
        left.addWidget(self.kind)
        threshold_row = QHBoxLayout()
        threshold_row.addWidget(self._eyebrow("MATCH THRESHOLD"))
        self.threshold_value = QLabel("70%")
        self.threshold_value.setObjectName("MonoValue")
        threshold_row.addStretch()
        threshold_row.addWidget(self.threshold_value)
        left.addLayout(threshold_row)
        self.threshold = QSlider(Qt.Orientation.Horizontal)
        self.threshold.setRange(0, 100)
        self.threshold.setValue(70)
        self.threshold.valueChanged.connect(self.refresh)
        left.addWidget(self.threshold)
        left.addWidget(self._separator())
        subject_header = QHBoxLayout()
        subject_header.addWidget(self._heading("SUBJECT QUEUE"))
        self.subject_count = QLabel("04")
        self.subject_count.setObjectName("MonoValue")
        subject_header.addStretch()
        subject_header.addWidget(self.subject_count)
        left.addLayout(subject_header)
        self.results = QListWidget()
        self.results.setMinimumHeight(220)
        self.results.currentRowChanged.connect(self.select)
        left.addWidget(self.results, 1)
        self.queue_footer = QLabel("SELECT A SUBJECT TO INSPECT TRACK DATA")
        self.queue_footer.setObjectName("Muted")
        self.queue_footer.setWordWrap(True)
        left.addWidget(self.queue_footer)
        body.addWidget(self.left_panel)

        # Main face-analysis viewport.
        center = QVBoxLayout()
        center.setSpacing(7)
        center_header = QHBoxLayout()
        center_header.addWidget(self._eyebrow("02  /  OPTICAL ANALYSIS VIEW"))
        center_header.addStretch()
        self.view_mode_label = QLabel("FACE LANDMARKS  /  68-POINT MODEL")
        self.view_mode_label.setObjectName("MonoValue")
        center_header.addWidget(self.view_mode_label)
        center.addLayout(center_header)
        self.view = Monitor()
        center.addWidget(self.view, 1)
        view_footer = QHBoxLayout()
        self.scan_toggle = QPushButton("SCAN OVERLAY  /  ON")
        self.scan_toggle.setCheckable(True)
        self.scan_toggle.setChecked(True)
        self.scan_toggle.toggled.connect(self._toggle_scan)
        self.mesh_toggle = QPushButton("FACIAL MESH  /  ON")
        self.mesh_toggle.setCheckable(True)
        self.mesh_toggle.setChecked(True)
        self.mesh_toggle.toggled.connect(self._toggle_mesh)
        self.landmark_toggle = QPushButton("LANDMARKS  /  ON")
        self.landmark_toggle.setCheckable(True)
        self.landmark_toggle.setChecked(True)
        self.landmark_toggle.toggled.connect(self._toggle_landmarks)
        view_footer.addWidget(self.scan_toggle)
        view_footer.addWidget(self.mesh_toggle)
        view_footer.addWidget(self.landmark_toggle)
        view_footer.addStretch()
        center.addLayout(view_footer)
        body.addLayout(center, 1)

        # Subject intelligence panel.
        self.right_panel = self._panel()
        self.right_panel.setFixedWidth(292)
        right = QVBoxLayout(self.right_panel)
        right.setContentsMargins(14, 13, 14, 13)
        right.setSpacing(10)
        right.addWidget(self._eyebrow("03  /  SUBJECT INTELLIGENCE"))
        identity_row = QHBoxLayout()
        identity_glyph = QLabel("F")
        identity_glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        identity_glyph.setFixedSize(55, 55)
        identity_glyph.setStyleSheet(
            "background:#102f3b;border:1px solid #3e9da7;border-radius:5px;"
            "color:#a4ffff;font-size:25px;font-weight:900;"
        )
        identity_text = QVBoxLayout()
        identity_text.setSpacing(4)
        self.identity_name = QLabel("SUBJECT ALPHA")
        self.identity_name.setStyleSheet(
            "color:#edfbff;font-size:13px;font-weight:900;"
        )
        self.identity_id = QLabel("TRACK ID  /  F-001")
        self.identity_id.setObjectName("MonoValue")
        self.identity_status = StatusPill("ENROLLED", MINT)
        identity_text.addWidget(self.identity_name)
        identity_text.addWidget(self.identity_id)
        identity_text.addWidget(self.identity_status, 0, Qt.AlignmentFlag.AlignLeft)
        identity_row.addWidget(identity_glyph)
        identity_row.addLayout(identity_text, 1)
        right.addLayout(identity_row)
        right.addWidget(self._separator())
        right.addWidget(self._eyebrow("MATCH QUALITY"))
        self.match_bar = ConfidenceBar("Identity similarity", 98, MINT)
        self.face_bar = ConfidenceBar("Face detection", 99, CYAN)
        self.pose_bar = ConfidenceBar("Pose / alignment", 96, AMBER)
        right.addWidget(self.match_bar)
        right.addWidget(self.face_bar)
        right.addWidget(self.pose_bar)
        right.addWidget(self._separator())
        right.addWidget(self._eyebrow("TRACK TELEMETRY"))
        self.detail = QLabel(
            "TRACK ID     F-001\nSTATE        LOCKED\nPOSITION     CENTER\nLAST SEEN    NOW"
        )
        self.detail.setObjectName("MonoValue")
        self.detail.setStyleSheet(
            "color:#9bd8df;font-family:'DejaVu Sans Mono';font-size:9px;"
            "line-height:1.6;"
        )
        self.detail.setMinimumHeight(88)
        right.addWidget(self.detail)
        right.addWidget(self._separator())
        right.addWidget(self._eyebrow("TRACK CONTROL"))
        self.action = QPushButton("▶  START TRACK")
        self.action.setObjectName("PrimaryAction")
        self.action.setMinimumHeight(38)
        self.action.clicked.connect(self.advance)
        right.addWidget(self.action)
        self.hint = QLabel("DEMO MODE — NO BIOMETRIC IDENTITY CLAIMS")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(
            "color:#d9a85e;font-size:8px;font-weight:800;letter-spacing:.6px;"
        )
        right.addWidget(self.hint)
        right.addStretch(1)
        body.addWidget(self.right_panel)

        # Bottom event strip.
        event_panel = self._panel()
        event_layout = QHBoxLayout(event_panel)
        event_layout.setContentsMargins(12, 8, 12, 8)
        event_layout.setSpacing(12)
        event_layout.addWidget(self._eyebrow("EVENT STREAM"))
        self.event_text = QLabel(
            "17:10:02  FACE ACQUIRED  /  F-001     •     17:10:03  LANDMARKS STABLE     •     17:10:04  MATCH CANDIDATE"
        )
        self.event_text.setStyleSheet(
            "color:#87a5b4;font-family:'DejaVu Sans Mono';font-size:8px;"
        )
        event_layout.addWidget(self.event_text, 1)
        self.event_state = StatusPill("NO ALARMS", MINT)
        event_layout.addWidget(self.event_state)
        root.addWidget(event_panel)

        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)
        self.view.picked.connect(self.pick)
        self.kind.currentIndexChanged.connect(self.refresh)
        self.change(0)

    @staticmethod
    def _panel():
        panel = QFrame()
        panel.setObjectName("VisionPanel")
        return panel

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

    def change(self, mode):
        self.group.button(mode).setChecked(True)
        self.view.mode = mode
        self.view_mode_label.setText(
            (
                "FACE LANDMARKS  /  68-POINT MODEL",
                "IDENTITY CANDIDATE  /  SIMILARITY ANALYSIS",
                "MULTI-FRAME TRACK  /  TEMPORAL LOCK",
                "SUBJECT FILTER  /  MATCH CANDIDATES",
            )[mode]
        )
        self.action.setText(
            (
                "▶  NEXT SUBJECT",
                "✓  VERIFY CANDIDATE",
                "◎  TRACK SELECTED",
                "◎  ACQUIRE SUBJECT",
            )[mode]
        )
        self.hint.setText(
            (
                "DEMO MODE — SYNTHETIC FACE / NO BIOMETRIC IDENTIFICATION",
                "SIMULATED MATCH SCORE — NOT A VERIFIED IDENTITY",
                "TRACK PATH IS SIMULATED — NO LIVE CAMERA INPUT",
                "FILTERED DEMO SUBJECTS — NO EXTERNAL DATABASE",
            )[mode]
        )
        self.refresh()

    def refresh(self, *_):
        level = self.threshold.value()
        self.threshold_value.setText(f"{level}%")
        mode_filter = self.kind.currentIndex()
        self.view.items = [
            item
            for item in FACES
            if item[2] >= level
            and (
                mode_filter == 0
                or (mode_filter == 1 and item[3] == "ENROLLED")
                or (mode_filter == 2 and item[3] == "UNENROLLED")
            )
        ]
        self.subject_count.setText(f"{len(self.view.items):02d}")
        self.results.blockSignals(True)
        self.results.clear()
        for face_id, name, score, enrollment, state in self.view.items:
            item = QListWidgetItem(
                f"{face_id}     {name}\n{enrollment}  /  {score:02d}%  /  {state}"
            )
            item.setData(Qt.ItemDataRole.UserRole, face_id)
            self.results.addItem(item)
        row = next(
            (
                i
                for i, item in enumerate(self.view.items)
                if self.view.active and item[0] == self.view.active[0]
            ),
            0 if self.view.items else -1,
        )
        self.results.setCurrentRow(row)
        self.results.blockSignals(False)
        self.select(row)

    def select(self, row):
        if row < 0 or row >= len(self.view.items):
            self.view.active = None
            self.action.setEnabled(False)
            self.identity_name.setText("NO SUBJECT SELECTED")
            self.identity_id.setText("TRACK ID  /  --")
            self.identity_status.setText("NO MATCH")
            self.identity_status.setStyleSheet(
                "color:#ffbf69;background:#332817;border:1px solid #88612f;"
                "border-radius:3px;padding:4px 8px;font-size:8px;font-weight:900;"
            )
            self.match_bar.set_value(0)
            self.face_bar.set_value(0)
            self.pose_bar.set_value(0)
            self.detail.setText(
                "TRACK ID     --\nSTATE        SEARCHING\nPOSITION     --\nLAST SEEN    --"
            )
            self.view.active = None
            self.view.update()
            return

        self.view.active = self.view.items[row]
        face_id, name, score, enrollment, state = self.view.active
        self.view.set_subject(face_id, name, score)
        self.identity_name.setText(name)
        self.identity_id.setText(f"TRACK ID  /  {face_id}")
        self.identity_status.setText(enrollment)
        self.identity_status.setStyleSheet(
            "color:%s;background:#102d2b;border:1px solid %s;border-radius:3px;"
            "padding:4px 8px;font-size:8px;font-weight:900;"
            % (
                MINT if enrollment == "ENROLLED" else AMBER,
                "#398c78" if enrollment == "ENROLLED" else "#9a7137",
            )
        )
        self.match_bar.set_value(score)
        self.face_bar.set_value(min(99, score + 1))
        self.pose_bar.set_value(max(60, score - 2))
        self.detail.setText(
            f"TRACK ID     {face_id}\nSTATE        {state}\n"
            f"POSITION     CENTER\nLAST SEEN    {self.view.t:05.1f} SEC"
        )
        self.metric_track.set_value(face_id, "LOCK ACQUIRED")
        self.metric_match.set_value(f"{score:.1f}", "CONFIDENCE %")
        self.action.setEnabled(True)
        self.view.update()

    def pick(self, key):
        for index, item in enumerate(self.view.items):
            if item[0] == key:
                self.results.setCurrentRow(index)
                break

    def advance(self):
        if not self.view.items:
            return
        if self.view.mode == 0:
            next_row = (self.results.currentRow() + 1) % self.results.count()
            self.results.setCurrentRow(next_row)
        elif self.view.mode == 1:
            self.event_text.setText(
                f"IDENTITY CANDIDATE REVIEWED  /  {self.view.active[0]}  •  DEMO RESULT ONLY"
            )
        else:
            self.view.track_state = "TRACKING"
            self.view.path.clear()
            self.event_text.setText(
                f"TRACK ACQUIRED  /  {self.view.active[0]}  •  TEMPORAL TRACKING ACTIVE"
            )
            self.view.update()

    def tick(self):
        self.view.t += 0.033
        if self.view.mode == 2 and self.view.active:
            self.view.path.append(QPointF(0.5 + 0.025 * sin(self.view.t * 0.7), 0.5))
            self.view.path = self.view.path[-120:]
        if self.view.active:
            self.detail.setText(
                f"TRACK ID     {self.view.active[0]}\n"
                f"STATE        {self.view.track_state}\n"
                "POSITION     CENTER\n"
                f"LAST SEEN    {self.view.t:05.1f} SEC"
            )
        self.view.update()

    def toggle(self, paused):
        self.pause.setText("▶  RESUME" if paused else "Ⅱ  PAUSE")
        if paused or not self.isVisible():
            self.timer.stop()
        else:
            self.timer.start()

    def _toggle_scan(self, enabled):
        self.view.show_scan = enabled
        self.scan_toggle.setText("SCAN OVERLAY  /  " + ("ON" if enabled else "OFF"))
        self.view.update()

    def _toggle_mesh(self, enabled):
        self.view.mesh_enabled = enabled
        self.mesh_toggle.setText("FACIAL MESH  /  " + ("ON" if enabled else "OFF"))
        self.view.update()

    def _toggle_landmarks(self, enabled):
        self.view.landmarks_enabled = enabled
        self.landmark_toggle.setText("LANDMARKS  /  " + ("ON" if enabled else "OFF"))
        self.view.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.toggle(self.pause.isChecked())

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)
