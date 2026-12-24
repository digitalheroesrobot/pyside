"""Reusable, project-independent PySide6 HUD widgets."""
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QVector3D
from PySide6.QtWidgets import QFrame, QLabel, QProgressBar, QPushButton, QVBoxLayout, QHBoxLayout
import numpy as np
import pyqtgraph.opengl as gl

DRONE_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "lod0.glb"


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
        self.setStyleSheet(f"QLabel{{background:{bg};color:{fg};border:1px solid {fg};border-radius:9px;padding:4px 9px;font-size:9px;font-weight:700;}}")


class TelemetryCard(QFrame):
    """Reusable metric card with optional progress bar."""
    def __init__(self, title, value="--", unit="", parent=None):
        super().__init__(parent)
        self.setObjectName("Panel")
        box = QVBoxLayout(self); box.setContentsMargins(12, 10, 12, 10); box.setSpacing(4)
        name = QLabel(title.upper()); name.setObjectName("Eyebrow"); box.addWidget(name)
        row = QHBoxLayout()
        self.value_label = QLabel(str(value)); self.value_label.setObjectName("MetricValue")
        self.unit_label = QLabel(unit); self.unit_label.setObjectName("MetricUnit")
        row.addWidget(self.value_label); row.addWidget(self.unit_label); row.addStretch(1)
        box.addLayout(row)
        self.progress = QProgressBar(); self.progress.setRange(0, 100); self.progress.setTextVisible(False); self.progress.hide()
        box.addWidget(self.progress)
    def set_value(self, value, unit=None):
        self.value_label.setText(str(value))
        if unit is not None: self.unit_label.setText(unit)
    def set_progress(self, value):
        self.progress.setValue(max(0, min(100, int(value)))); self.progress.show()


class _ModelLoader(QThread):
    loaded = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            import trimesh

            model_path = DRONE_MODEL_PATH
            if not model_path.is_file():
                raise FileNotFoundError(f"Drone model not found: {model_path}")

            # Load the GLB as a scene so every node's transform is preserved.
            scene = trimesh.load(str(model_path), file_type="glb", force="scene")
            meshes = []

            # Iterate scene graph nodes explicitly. This is more reliable across
            # trimesh versions than relying on Scene.dump() return behavior.
            for node_name in scene.graph.nodes_geometry:
                transform, geometry_name = scene.graph[node_name]
                geometry = scene.geometry[geometry_name].copy()
                geometry.apply_transform(transform)

                if not isinstance(geometry, trimesh.Trimesh) or len(geometry.faces) == 0:
                    continue

                vertices = np.asarray(geometry.vertices, dtype=np.float32)
                faces = np.asarray(geometry.faces, dtype=np.uint32)
                colors = None
                try:
                    vertex_colors = geometry.visual.to_color().vertex_colors
                    if len(vertex_colors) == len(vertices):
                        colors = np.asarray(vertex_colors, dtype=np.float32) / 255.0
                except Exception:
                    pass
                meshes.append((vertices, faces, colors))

            if not meshes:
                # Some simple GLBs contain geometry without named scene nodes.
                for geometry in scene.geometry.values():
                    if not isinstance(geometry, trimesh.Trimesh) or len(geometry.faces) == 0:
                        continue
                    meshes.append((
                        np.asarray(geometry.vertices, dtype=np.float32),
                        np.asarray(geometry.faces, dtype=np.uint32),
                        None,
                    ))

            if not meshes:
                raise ValueError("GLB loaded, but it contains no renderable triangle meshes.")

            self.loaded.emit(meshes)
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")

class Drone3DView(QFrame):
    """Interactive viewport loading the repository-local models/lod0.glb asset."""
    def __init__(self, parent=None):
        super().__init__(parent); self.setObjectName("Panel")
        self._model_items = []
        layout = QVBoxLayout(self); layout.setContentsMargins(2, 2, 2, 2)
        self.view = gl.GLViewWidget(); self.view.setBackgroundColor((5, 12, 19, 255))
        self.view.setCameraPosition(distance=2.9, elevation=23, azimuth=42)
        self.view.opts["center"] = QVector3D(0, 0, 0); layout.addWidget(self.view)
        grid = gl.GLGridItem(); grid.setSize(4, 4, 0); grid.setSpacing(.25, .25, .25); self.view.addItem(grid)
        axes = gl.GLAxisItem(); axes.setSize(.7, .7, .7); self.view.addItem(axes)
        self.model_status = QLabel("LOADING CC0 DRONE GLB MODEL…")
        self.model_status.setStyleSheet("color:#70dcd2;background:#101d27;padding:6px;border-radius:4px;font-size:9px;font-weight:700;")
        layout.addWidget(self.model_status)
        self._loader = _ModelLoader(self)
        self._loader.loaded.connect(self._install_model)
        self._loader.failed.connect(self._model_failed)
        self._loader.start()

    def _install_model(self, meshes):
        all_vertices = np.concatenate([item[0] for item in meshes], axis=0)
        low, high = all_vertices.min(axis=0), all_vertices.max(axis=0)
        center = (low + high) / 2
        scale = 1.65 / max(float((high - low).max()), 1e-6)
        for vertices, faces, colors in meshes:
            # glTF is Y-up; the viewport uses Z-up.
            v = (vertices - center) * scale
            v = np.column_stack((v[:, 0], -v[:, 2], v[:, 1])).astype(np.float32)
            item = gl.GLMeshItem(vertexes=v, faces=faces, vertexColors=colors,
                                 smooth=False, drawFaces=True, drawEdges=False,
                                 shader="shaded", glOptions="opaque")
            self.view.addItem(item); self._model_items.append(item)
        self.model_status.setText("LOCAL 3D MODEL LOADED  /  models/lod0.glb")
        self.model_status.setStyleSheet("color:#64e0d2;background:#102923;padding:6px;border-radius:4px;font-size:9px;font-weight:700;")

    def _model_failed(self, reason):
        self.model_status.setText(f"3D MODEL LOAD FAILED: {reason}")
        self.model_status.setWordWrap(True)
        self.model_status.setToolTip(reason)
        self.model_status.setStyleSheet("color:#f1c76b;background:#332b1c;padding:6px;border-radius:4px;font-size:9px;font-weight:700;")
