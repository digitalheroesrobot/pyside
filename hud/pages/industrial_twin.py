"""Industrial digital-twin HUD for robotic manufacturing cells.

Robot motion, PLC values and production telemetry are demonstration data until
a hardware or simulator adapter is connected.
"""

import json
import math
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QComboBox,
    QPushButton,
    QSlider,
    QFileDialog,
    QProgressBar,
)

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEngineSettings

    WEBENGINE_AVAILABLE = True
except ImportError:
    WEBENGINE_AVAILABLE = False


ROOT = Path(__file__).resolve().parents[2]
ROBOT_MODEL_DIR = ROOT / "models" / "robot"


class IndustrialTwinPage(QWidget):
    """Factory automation overview with a Three.js robot-cell digital twin."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tick = 0
        self._joint_values = [0, -32, 58, 0, 64, 0]
        self._build_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_demo)
        self._timer.start(250)

    def _label(self, text, color="#a8c5c9", size=9, bold=True):
        label = QLabel(text)
        label.setStyleSheet(
            f"color:{color};font-size:{size}px;font-weight:{'900' if bold else '500'};"
            "letter-spacing:.7px;background:transparent;"
        )
        return label

    def _panel(self, title, subtitle=""):
        frame = QFrame()
        frame.setStyleSheet(
            "QFrame{background:#0a151b;border:1px solid #23434a;border-radius:5px;}"
        )
        box = QVBoxLayout(frame)
        box.setContentsMargins(11, 9, 11, 10)
        box.setSpacing(7)
        head = QHBoxLayout()
        head.addWidget(self._label(title, "#d4f3ed", 9))
        head.addStretch()
        head.addWidget(self._label("● ONLINE", "#65e6b1", 7))
        box.addLayout(head)
        if subtitle:
            box.addWidget(self._label(subtitle, "#63858a", 7, False))
        return frame, box

    def _metric(self, caption, value, unit=""):
        panel = QFrame()
        panel.setStyleSheet(
            "QFrame{background:#0c1e23;border:1px solid #24505a;border-radius:4px;}"
        )
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(9, 6, 9, 6)
        layout.setSpacing(2)
        layout.addWidget(self._label(caption, "#6f9998", 7))
        row = QHBoxLayout()
        value_label = self._label(value, "#d9fff1", 19)
        row.addWidget(value_label)
        row.addStretch()
        row.addWidget(self._label(unit, "#7bb4a7", 7))
        layout.addLayout(row)
        return panel, value_label

    def _build_ui(self):
        self.setObjectName("IndustrialTwinPage")
        self.setStyleSheet(
            "QWidget#IndustrialTwinPage{background:#050d11;} QLabel{background:transparent;}"
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 9, 12, 10)
        root.setSpacing(8)

        header = QHBoxLayout()
        header.addWidget(
            self._label("AEROS  /  INDUSTRIAL DIGITAL TWIN", "#d9fff3", 17)
        )
        header.addStretch()
        header.addWidget(self._label("FACTORY CELL 01", "#a7d8c9", 9))
        header.addSpacing(14)
        header.addWidget(self._label("● SIMULATION MODE", "#e7bd72", 8))
        root.addLayout(header)

        metrics = QHBoxLayout()
        self.oee_panel, self.oee_value = self._metric("OEE", "87.4", "%")
        self.cycle_panel, self.cycle_value = self._metric("CYCLE TIME", "12.8", "s")
        self.output_panel, self.output_value = self._metric("OUTPUT", "248", "pcs")
        self.reject_panel, self.reject_value = self._metric("REJECT RATE", "0.8", "%")
        for item in (
            self.oee_panel,
            self.cycle_panel,
            self.output_panel,
            self.reject_panel,
        ):
            metrics.addWidget(item, 1)
        root.addLayout(metrics)

        work = QHBoxLayout()
        work.setSpacing(8)
        root.addLayout(work, 1)

        left, left_box = self._panel("CELL OVERVIEW", "LINE 01  /  ROBOTIC WORKSTATION")
        left.setMinimumWidth(205)
        left.setMaximumWidth(255)
        left_box.addWidget(self._label("PRODUCTION FLOW", "#73b7a5", 8))
        for name, state, color in (
            ("INFEED CONVEYOR", "RUNNING", "#62e5a8"),
            ("VISION INSPECTION", "READY", "#62e5a8"),
            ("ROBOT STATION", "CYCLE", "#75d9f1"),
            ("SPRAY / PROCESS", "STANDBY", "#e7bd72"),
            ("OUTFEED CONVEYOR", "RUNNING", "#62e5a8"),
        ):
            row = QHBoxLayout()
            row.addWidget(self._label(name, "#9ab8b7", 7))
            row.addStretch()
            row.addWidget(self._label("● " + state, color, 7))
            left_box.addLayout(row)
        left_box.addSpacing(8)
        left_box.addWidget(self._label("CELL SENSORS", "#73b7a5", 8))
        self.sensor_labels = []
        for name in (
            "Safety scanner",
            "Part present",
            "Door interlock",
            "Air pressure",
        ):
            row = QHBoxLayout()
            row.addWidget(self._label(name, "#91aaa9", 8, False))
            row.addStretch()
            value = self._label("NORMAL", "#65e6b1", 7)
            row.addWidget(value)
            left_box.addLayout(row)
            self.sensor_labels.append(value)
        left_box.addStretch()
        work.addWidget(left, 0)

        center, center_box = self._panel(
            "3D FACTORY CELL  /  DIGITAL TWIN",
            "PERSPECTIVE VIEW  ·  ROBOT / CONVEYOR / WORKPIECE",
        )
        model_bar = QHBoxLayout()
        self.robot_select = QComboBox()
        self.robot_select.addItems(["OpenArmX V10", "AUBO i5 / i5FB"])
        self.robot_select.setStyleSheet(
            "QComboBox{background:#10252a;color:#d8f5ec;border:1px solid #35615b;padding:7px;min-width:150px;}"
        )
        self.robot_select.currentTextChanged.connect(self._select_robot)
        model_bar.addWidget(self._label("ROBOT PLATFORM", "#7fa8a1", 7))
        model_bar.addWidget(self.robot_select)
        browse = QPushButton("LOAD ROBOT MODEL  /  GLB")
        browse.setStyleSheet(
            "QPushButton{background:#12352f;color:#9df4d1;border:1px solid #367c68;padding:7px;font-weight:900;font-size:8px;} QPushButton:hover{background:#1b4b40;}"
        )
        browse.clicked.connect(self._browse_model)
        model_bar.addWidget(browse)
        model_bar.addStretch()
        center_box.addLayout(model_bar)

        if WEBENGINE_AVAILABLE:
            self.viewer = QWebEngineView()
            self.viewer.setMinimumHeight(430)
            self.viewer.setStyleSheet("background:#071217;border:1px solid #1c4146;")
            settings = self.viewer.settings()
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True
            )
            settings.setAttribute(
                QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False
            )
            html = (
                Path(__file__).resolve().parents[1] / "three" / "industrial_twin.html"
            )
            self.viewer.load(QUrl.fromLocalFile(str(html)))
            center_box.addWidget(self.viewer, 1)
        else:
            self.viewer = None
            center_box.addWidget(
                self._label(
                    "QtWebEngine is required for the 3D digital twin.", "#e7bd72", 10
                )
            )
        self.model_status = self._label(
            "PROCEDURAL ROBOT MODEL  ·  LOAD A GLB ASSET TO VIEW THE EXACT ROBOT",
            "#e3bd75",
            7,
            False,
        )
        center_box.addWidget(self.model_status)
        work.addWidget(center, 1)

        right, right_box = self._panel(
            "ROBOT CONTROL", "6-AXIS JOINT MONITOR  /  DEMO VALUES"
        )
        right.setMinimumWidth(220)
        right.setMaximumWidth(285)
        self.joint_value_labels = []
        self.joint_sliders = []
        for index, value in enumerate(self._joint_values, start=1):
            row = QHBoxLayout()
            row.addWidget(self._label(f"J{index}", "#9cc5b8", 8))
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(-180, 180)
            slider.setValue(value)
            slider.valueChanged.connect(lambda v, i=index - 1: self._set_joint(i, v))
            row.addWidget(slider, 1)
            value_label = self._label(f"{value:+04d}°", "#d9fff1", 8)
            row.addWidget(value_label)
            right_box.addLayout(row)
            self.joint_sliders.append(slider)
            self.joint_value_labels.append(value_label)
        right_box.addSpacing(8)
        right_box.addWidget(self._label("ROBOT STATE", "#73b7a5", 8))
        self.robot_state = self._label("AUTO CYCLE  /  READY", "#65e6b1", 9)
        right_box.addWidget(self.robot_state)
        self.cycle_progress = QProgressBar()
        self.cycle_progress.setRange(0, 100)
        self.cycle_progress.setValue(62)
        self.cycle_progress.setTextVisible(False)
        self.cycle_progress.setStyleSheet(
            "QProgressBar{background:#152a2d;border:0;height:7px;} QProgressBar::chunk{background:#4bd6a2;}"
        )
        right_box.addWidget(self.cycle_progress)
        right_box.addWidget(self._label("TASK QUEUE", "#73b7a5", 8))
        self.task_labels = []
        for task in (
            "01  PICK WORKPIECE",
            "02  PROCESS / ASSEMBLE",
            "03  QUALITY CHECK",
            "04  PLACE ON OUTFEED",
        ):
            value = self._label(task + "   ·  QUEUED", "#8ca8a3", 7, False)
            right_box.addWidget(value)
            self.task_labels.append(value)
        right_box.addStretch()
        work.addWidget(right, 0)

        footer, footer_box = self._panel(
            "INDUSTRIAL NETWORK / SYSTEM STATUS",
            "DEMO DATA  ·  NO PLC OR ROBOT CONTROLLER CONNECTED",
        )
        status_row = QHBoxLayout()
        for text in (
            "ROBOT LINK  /  SIMULATED",
            "PLC  /  SIMULATED",
            "VISION  /  READY",
            "SAFETY I/O  /  NORMAL",
            "CONVEYOR  /  0.25 m/s",
        ):
            status_row.addWidget(self._label(text, "#8ab9a7", 8))
        footer_box.addLayout(status_row)
        root.addWidget(footer)

    def _select_robot(self, name):
        self.model_status.setText(
            f"{name.upper()}  ·  PROCEDURAL PREVIEW; LOAD THE MATCHING GLB FOR THE EXACT MODEL"
        )
        if self.viewer:
            self.viewer.page().runJavaScript(f"setRobotProfile({json.dumps(name)});")

    def _browse_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Load industrial robot model",
            str(ROBOT_MODEL_DIR),
            "3D robot models (*.glb *.gltf)",
        )
        if not path:
            return
        if self.viewer:
            self.viewer.page().runJavaScript(
                f"loadRobotModel({json.dumps(QUrl.fromLocalFile(path).toString())});"
            )
            self.model_status.setText(
                Path(path).name.upper() + "  ·  EXTERNAL GLB MODEL LOADED"
            )

    def _set_joint(self, index, value):
        self._joint_values[index] = value
        self.joint_value_labels[index].setText(f"{value:+04d}°")
        if self.viewer:
            self.viewer.page().runJavaScript(f"setJointValue({index}, {value});")

    def _update_demo(self):
        self._tick += 1
        phase = self._tick * 0.08
        self.oee_value.setText(f"{87.4 + 1.2 * math.sin(phase):.1f}")
        self.cycle_value.setText(f"{12.8 + 0.35 * math.sin(phase * 0.7):.1f}")
        self.output_value.setText(str(248 + self._tick // 24))
        self.reject_value.setText(f"{0.8 + 0.08 * math.sin(phase * 0.4):.1f}")
        self.cycle_progress.setValue(50 + int(48 * (0.5 + 0.5 * math.sin(phase))))
        if self.viewer and self._tick % 2 == 0:
            self.viewer.page().runJavaScript(
                "if (typeof window.advanceFactoryScene === 'function') "
                "{ window.advanceFactoryScene(0.25); }"
            )
