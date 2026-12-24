"""Reusable, project-independent PySide6 HUD widgets."""
from pathlib import Path
import traceback

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QVector3D
from PySide6.QtWidgets import (
    QComboBox, QFrame, QLabel, QProgressBar, QPushButton,
    QVBoxLayout, QHBoxLayout,
)
import numpy as np
import pyqtgraph.opengl as gl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DRONE_MODELS_DIR = PROJECT_ROOT / "models" / "drone"


class HudButton(QPushButton):
    """Reusable action button. variant: default, primary, or danger."""
    def __init__(self, text, variant="default", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName({"primary": "PrimaryButton", "danger": "DangerButton"}.get(variant, ""))


class StatusPill(QLabel):
    """Reusable compact connection/health indicator."""
    COLORS = {"online": ("#123b38", "#55e5d5"), "warning": ("#40351c", "#f1c76b"),
              "offline": ("#3e2028", "#f17d8d"), "neutral": ("#1b2a35", "#a8bfcc")}

    def __init__(self, text, state="neutral", parent=None):
        super().__init__(text.upper(), parent)
        self.set_state(state)

    def set_state(self, state):
        bg, fg = self.COLORS.get(state, self.COLORS["neutral"])
        self.setStyleSheet(
            f"QLabel{{background:{bg};color:{fg};border:1px solid {fg};"
            "border-radius:9px;padding:4px 9px;font-size:9px;font-weight:700;}"
        )


class TelemetryCard(QFrame):
    """Reusable metric card with optional progress bar."""
    def __init__(self, title, value="--", unit="", parent=None):
        super().__init__(parent)
        self.setObjectName("Panel")
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(4)
        name = QLabel(title.upper())
        name.setObjectName("Eyebrow")
        box.addWidget(name)
        row = QHBoxLayout()
        self.value_label = QLabel(str(value))
        self.value_label.setObjectName("MetricValue")
        self.unit_label = QLabel(unit)
        self.unit_label.setObjectName("MetricUnit")
        row.addWidget(self.value_label)
        row.addWidget(self.unit_label)
        row.addStretch(1)
        box.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.hide()
        box.addWidget(self.progress)

    def set_value(self, value, unit=None):
        self.value_label.setText(str(value))
        if unit is not None:
            self.unit_label.setText(unit)

    def set_progress(self, value):
        self.progress.setValue(max(0, min(100, int(value))))
        self.progress.show()


class _STLModelLoader(QThread):
    """Load and validate an STL off the GUI thread."""
    loaded = Signal(str, object, object)
    failed = Signal(str, str)

    def __init__(self, model_path, parent=None):
        super().__init__(parent)
        self.model_path = Path(model_path)

    def run(self):
        try:
            import trimesh

            if not self.model_path.is_file():
                raise FileNotFoundError(f"Drone model not found: {self.model_path}")

            geometry = trimesh.load(str(self.model_path), file_type="stl", force="mesh")
            if isinstance(geometry, trimesh.Scene):
                geometry = geometry.to_geometry()
            if not isinstance(geometry, trimesh.Trimesh) or geometry.faces.size == 0:
                raise ValueError("The STL contains no renderable triangle mesh.")

            vertices = np.asarray(geometry.vertices, dtype=np.float32)
            faces = np.asarray(geometry.faces, dtype=np.uint32)
            if vertices.ndim != 2 or vertices.shape[1] != 3 or not len(vertices):
                raise ValueError(f"Invalid vertex array shape: {vertices.shape}")
            if faces.ndim != 2 or faces.shape[1] != 3 or not len(faces):
                raise ValueError(f"Invalid triangle array shape: {faces.shape}")
            if not np.isfinite(vertices).all() or int(faces.max()) >= len(vertices):
                raise ValueError("The STL contains invalid vertices or triangle indices.")

            self.loaded.emit(str(self.model_path), vertices, faces)
        except Exception:
            self.failed.emit(str(self.model_path), traceback.format_exc())


class Drone3DView(QFrame):
    """Interactive viewport with an automatically discovered STL drone library."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Panel")
        self._model_items = []
        self._loader = None
        self._requested_model = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 9, 10, 9)
        layout.setSpacing(7)

        toolbar = QHBoxLayout()
        title = QLabel("DRONE MODEL LIBRARY")
        title.setObjectName("Eyebrow")
        toolbar.addWidget(title)
        toolbar.addStretch(1)
        self.model_selector = QComboBox()
        self.model_selector.setMinimumWidth(205)
        self.model_selector.setToolTip("Select a drone model from models/drone/")
        self.model_selector.setStyleSheet(
            "QComboBox{background:#14232e;color:#dcecf2;border:1px solid #31505e;"
            "border-radius:5px;padding:7px 10px;font-size:10px;font-weight:700;}"
            "QComboBox QAbstractItemView{background:#14232e;color:#dcecf2;"
            "selection-background-color:#17645f;}"
        )
        toolbar.addWidget(self.model_selector)
        layout.addLayout(toolbar)

        self.view = gl.GLViewWidget()
        self.view.setBackgroundColor((5, 12, 19, 255))
        self.view.setCameraPosition(distance=2.9, elevation=23, azimuth=42)
        self.view.opts["center"] = QVector3D(0, 0, 0)
        layout.addWidget(self.view, 1)

        grid = gl.GLGridItem()
        grid.setSize(4, 4, 0)
        grid.setSpacing(.25, .25, .25)
        self.view.addItem(grid)
        axes = gl.GLAxisItem()
        axes.setSize(.7, .7, .7)
        self.view.addItem(axes)

        self.model_status = QLabel("SCANNING LOCAL DRONE MODEL LIBRARY…")
        self.model_status.setStyleSheet(
            "color:#70dcd2;background:#101d27;padding:6px;border-radius:4px;"
            "font-size:9px;font-weight:700;"
        )
        layout.addWidget(self.model_status)

        self._populate_model_library()
        self.model_selector.currentIndexChanged.connect(self._select_model)

    def _populate_model_library(self):
        self.model_selector.clear()
        DRONE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        model_paths = sorted(DRONE_MODELS_DIR.glob("*.stl"), key=lambda p: p.name.lower())
        for path in model_paths:
            display_name = path.stem.replace("-", " ").replace("_", " ").title()
            self.model_selector.addItem(display_name, str(path))

        if not model_paths:
            self.model_selector.setEnabled(False)
            self.model_status.setText("NO STL MODELS FOUND  /  ADD FILES TO models/drone/")
            self.model_status.setStyleSheet(
                "color:#f1c76b;background:#332b1c;padding:6px;border-radius:4px;"
                "font-size:9px;font-weight:700;"
            )
            return
        self.model_selector.setEnabled(True)
        self._select_model(0)

    def _select_model(self, index):
        if index < 0:
            return
        model_path = self.model_selector.itemData(index)
        if not model_path:
            return
        self._requested_model = model_path
        self.model_selector.setEnabled(False)
        self.model_status.setText(f"LOADING  /  {Path(model_path).name.upper()}")
        self.model_status.setStyleSheet(
            "color:#70dcd2;background:#101d27;padding:6px;border-radius:4px;"
            "font-size:9px;font-weight:700;"
        )
        self._loader = _STLModelLoader(model_path, self)
        self._loader.loaded.connect(self._install_model)
        self._loader.failed.connect(self._model_failed)
        self._loader.finished.connect(lambda: self.model_selector.setEnabled(True))
        self._loader.start()

    def _install_model(self, model_path, vertices, faces):
        if model_path != self._requested_model:
            return
        try:
            low = vertices.min(axis=0)
            high = vertices.max(axis=0)
            center = (low + high) / 2.0
            extent = float((high - low).max())
            if not np.isfinite(extent) or extent <= 1e-9:
                raise ValueError("The STL has zero or invalid model dimensions.")

            # Normalize every model to the same viewport footprint.
            normalized = ((vertices - center) * (1.65 / extent)).astype(np.float32)
            colors = np.tile(np.array([[0.22, 0.78, 0.76, 1.0]], dtype=np.float32),
                             (len(normalized), 1))
            item = gl.GLMeshItem(
                vertexes=normalized,
                faces=faces,
                vertexColors=colors,
                smooth=True,
                drawFaces=True,
                drawEdges=False,
                shader="shaded",
                glOptions="opaque",
            )

            for old_item in self._model_items:
                self.view.removeItem(old_item)
            self._model_items.clear()
            self.view.addItem(item)
            self._model_items.append(item)
            self.view.setCameraPosition(distance=2.9, elevation=23, azimuth=42)
            self.view.opts["center"] = QVector3D(0, 0, 0)

            name = Path(model_path).stem.replace("-", " ").replace("_", " ").upper()
            self.model_status.setText(
                f"MODEL READY  /  {name}  /  {len(faces):,} TRIANGLES"
            )
            self.model_status.setStyleSheet(
                "color:#64e0d2;background:#102923;padding:6px;border-radius:4px;"
                "font-size:9px;font-weight:700;"
            )
        except Exception:
            self._model_failed(model_path, traceback.format_exc())

    def _model_failed(self, model_path, reason):
        if model_path != self._requested_model:
            return
        self.model_status.setText(f"MODEL LOAD FAILED  /  {Path(model_path).name}")
        self.model_status.setWordWrap(True)
        self.model_status.setToolTip(reason)
        self.model_status.setStyleSheet(
            "color:#f1c76b;background:#332b1c;padding:6px;border-radius:4px;"
            "font-size:9px;font-weight:700;"
        )
        print(f"\n[Drone3DView] STL model loading failed: {model_path}\n{reason}", flush=True)
