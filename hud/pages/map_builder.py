"""Offline 3D terrain model importer and Flight Deck handoff."""

import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from PySide6.QtCore import QUrl, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

try:
    import trimesh
except ImportError:
    trimesh = None

try:
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    QWebEnginePage = None
    QWebEngineSettings = None
    QWebEngineView = None

PAGE_DIR = Path(__file__).resolve().parents[1]
MAP_BUILDER_HTML = PAGE_DIR / "three" / "map_builder.html"
TERRAIN_DIR = PAGE_DIR / "models" / "terrain"
MANIFEST_PATH = TERRAIN_DIR / "terrain_manifest.json"
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
MAP_LIBRARY_DIR = REPOSITORY_ROOT / "maps" / "glb"
MAP_LIBRARY_FILES = (
    ("map.glb", "Terrain Environment 01"),
    ("map1.glb", "Terrain Environment 02"),
    ("map2.glb", "Terrain Environment 03"),
)
SUPPORTED_FORMATS = {".glb", ".gltf", ".obj", ".fbx", ".stl"}


if QWebEnginePage is not None:

    class TerrainPreviewPage(QWebEnginePage):
        """Intercept terrain-card selection and synchronize the Flight Deck."""

        terrainSelected = Signal(int)

        def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
            if url.scheme() == "aeros-terrain" and url.host() == "select":
                try:
                    self.terrainSelected.emit(int(url.path().strip("/")))
                except ValueError:
                    pass
                return False
            return super().acceptNavigationRequest(url, navigation_type, is_main_frame)

else:
    TerrainPreviewPage = None


class MapBuilderPage(QWidget):
    """Import local terrain assets, preview them, and publish them to Flight Deck."""

    terrainModelsChanged = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("MapBuilderPage")
        self.setStyleSheet("QWidget#MapBuilderPage { background:#071018; }")
        self._models = self._discover_models()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        toolbar = QHBoxLayout()
        title = QLabel("3D TERRAIN MODEL IMPORTER")
        title.setStyleSheet(
            "color:#70e1d5;font-size:12px;font-weight:900;letter-spacing:1.5px;"
        )
        toolbar.addWidget(title)
        toolbar.addStretch(1)
        self.status = QLabel("OFFLINE / LOCAL MODEL LIBRARY")
        self.status.setStyleSheet("color:#8ca7b5;font-size:9px;font-weight:800;")
        toolbar.addWidget(self.status)
        self.import_button = QPushButton("IMPORT TERRAIN MODEL")
        self.import_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.import_button.setStyleSheet(
            "QPushButton{background:#55d9ce;color:#071619;border:0;border-radius:4px;"
            "padding:10px 14px;font-size:9px;font-weight:900;}"
            "QPushButton:hover{background:#78eee3;}"
        )
        self.import_button.clicked.connect(self._import_model)
        toolbar.addWidget(self.import_button)
        layout.addLayout(toolbar)

        transform_row = QHBoxLayout()
        transform_row.addWidget(QLabel("MODEL"))
        self.model_selector = QComboBox()
        self.model_selector.setMinimumWidth(180)
        self.model_selector.currentIndexChanged.connect(self._load_selected_transform)
        transform_row.addWidget(self.model_selector)
        self.transform_fields = {}
        for key, label, minimum, maximum, step, value in (
            ("x", "WORLD X", -10000000, 10000000, 1.0, 0.0),
            ("y", "WORLD Y", -10000000, 10000000, 1.0, 0.0),
            ("z", "WORLD Z", -10000000, 10000000, 0.5, 0.0),
            ("scale", "SCALE", 0.001, 10000000.0, 0.1, 1.0),
            ("yaw", "HEADING °", -360.0, 360.0, 1.0, 0.0),
        ):
            transform_row.addWidget(QLabel(label))
            field = QDoubleSpinBox()
            field.setRange(minimum, maximum)
            field.setDecimals(3)
            field.setSingleStep(step)
            field.setValue(value)
            field.setMinimumWidth(90)
            field.setStyleSheet(
                "QDoubleSpinBox{background:#10212c;color:#dceaf0;border:1px solid #294353;"
                "padding:5px;font-size:9px;}"
            )
            field.editingFinished.connect(self._apply_selected_transform)
            self.transform_fields[key] = field
            transform_row.addWidget(field)
        layout.addLayout(transform_row)
        self._refresh_model_selector()

        if QWebEngineView is None:
            message = QLabel("3D TERRAIN PREVIEW REQUIRES PySide6 QtWebEngine.")
            message.setWordWrap(True)
            message.setStyleSheet(
                "color:#f1c76b;background:#071018;padding:32px;font-weight:700;"
            )
            layout.addWidget(message, 1)
            return
        if not MAP_BUILDER_HTML.is_file():
            message = QLabel(f"3D Map Builder page not found: {MAP_BUILDER_HTML}")
            message.setWordWrap(True)
            message.setStyleSheet(
                "color:#f1c76b;background:#071018;padding:32px;font-weight:700;"
            )
            layout.addWidget(message, 1)
            return

        self.web = QWebEngineView(self)
        self.web.setPage(TerrainPreviewPage(self.web))
        self.web.page().terrainSelected.connect(self._select_model_from_preview)
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        settings = self.web.settings()
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True
        )
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False
        )
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        self.web.setStyleSheet("background:#071018;border:0;")
        self.web.loadFinished.connect(self._on_page_ready)
        layout.addWidget(self.web, 1)
        self.web.load(QUrl.fromLocalFile(str(MAP_BUILDER_HTML)))

    @property
    def terrain_models(self):
        return list(self._models)

    def _discover_models(self):
        """Load the three committed terrain environments plus imported local assets."""
        models = []
        for filename, title in MAP_LIBRARY_FILES:
            path = MAP_LIBRARY_DIR / filename
            if not path.is_file():
                continue
            models.append(
                {
                    "title": title,
                    "file": filename,
                    "url": QUrl.fromLocalFile(str(path.resolve())).toString(),
                    "source_format": "GLB",
                    "position": [0.0, -1.42, 0.0],
                    "base_position": [0.0, 0.0, 0.0],
                    "world_offset": [0.0, 0.0, 0.0],
                    "yaw_deg": 0.0,
                    "scale": 1.0,
                    "rotation_y": 0.0,
                    "library_model": True,
                }
            )

        TERRAIN_DIR.mkdir(parents=True, exist_ok=True)
        try:
            manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            manifest = []
        by_file = {
            item.get("file"): item
            for item in manifest
            if isinstance(item, dict) and item.get("file")
        }
        for path in sorted(TERRAIN_DIR.glob("*.glb"), key=lambda p: p.name.lower()):
            item = by_file.get(path.name, {})
            saved_position = item.get("position", [0.0, -1.42, 0.0])
            models.append(
                {
                    "title": item.get(
                        "title", path.stem.replace("_", " ").replace("-", " ").title()
                    ),
                    "file": path.name,
                    "url": QUrl.fromLocalFile(str(path.resolve())).toString(),
                    "bounds": item.get("bounds", {}),
                    "source_format": item.get("source_format", "GLB"),
                    "position": saved_position,
                    "base_position": item.get(
                        "base_position",
                        [
                            saved_position[0],
                            saved_position[1] + 1.42,
                            saved_position[2],
                        ],
                    ),
                    "world_offset": item.get("world_offset", [0.0, 0.0, 0.0]),
                    "yaw_deg": item.get("yaw_deg", 0.0),
                    "scale": item.get("scale", 1.0),
                    "rotation_y": item.get("rotation_y", 0.0),
                }
            )
        return models

    def select_environment(self, index):
        """Select an environment from the shared terrain library."""
        if 0 <= index < self.model_selector.count():
            self.model_selector.setCurrentIndex(index)

    @property
    def selected_terrain_models(self):
        index = self.model_selector.currentIndex()
        if 0 <= index < len(self._models):
            return [self._models[index]]
        return []

    def _select_model_from_preview(self, index):
        if 0 <= index < self.model_selector.count():
            self.model_selector.setCurrentIndex(index)

    def _on_page_ready(self, ok):
        if not ok:
            self.status.setText("3D PREVIEW PAGE LOAD FAILED")
            return
        self._publish_preview_models()
        self.terrainModelsChanged.emit(self.selected_terrain_models)

    def _publish_preview_models(self):
        if hasattr(self, "web"):
            payload = json.dumps(self._models, ensure_ascii=True)
            selected = self.model_selector.currentIndex()
            self.web.page().runJavaScript(
                f"window.setTerrainModels({payload}, {selected});"
            )

    def _import_model(self):
        if trimesh is None:
            self.status.setText("TRIMESH IS REQUIRED — CHECK PROJECT REQUIREMENTS")
            return
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Import 3D terrain model",
            str(Path.home()),
            "3D models (*.glb *.gltf *.obj *.fbx *.stl);;All files (*)",
        )
        if not selected:
            return
        source = Path(selected)
        suffix = source.suffix.lower()
        if suffix not in SUPPORTED_FORMATS:
            self.status.setText("UNSUPPORTED MODEL FORMAT")
            return
        self.import_button.setEnabled(False)
        self.status.setText("IMPORTING / CONVERTING MODEL…")
        try:
            try:
                scene = trimesh.load(str(source), force="scene", process=False)
            except Exception:
                if suffix != ".fbx":
                    raise
                blender = shutil.which("blender")
                if not blender:
                    raise RuntimeError(
                        "FBX import requires Blender or an Assimp-enabled Trimesh installation."
                    )
                with tempfile.TemporaryDirectory(prefix="aeros_fbx_") as temp_dir:
                    converted = Path(temp_dir) / "converted.glb"
                    script = (
                        "import bpy; "
                        "bpy.ops.object.select_all(action='SELECT'); "
                        "bpy.ops.object.delete(use_global=False); "
                        f"bpy.ops.import_scene.fbx(filepath={str(source)!r}); "
                        f"bpy.ops.export_scene.gltf(filepath={str(converted)!r}, export_format='GLB')"
                    )
                    subprocess.run(
                        [blender, "--background", "--python-expr", script],
                        check=True,
                        capture_output=True,
                        text=True,
                        timeout=180,
                    )
                    if not converted.is_file():
                        raise RuntimeError("Blender did not produce a GLB conversion.")
                    scene = trimesh.load(str(converted), force="scene", process=False)
            if isinstance(scene, trimesh.Trimesh):
                scene = trimesh.Scene(scene)
            if suffix == ".stl":
                # STL convention is commonly Z-up; Three.js terrain is Y-up.
                z_up_to_y_up = trimesh.transformations.rotation_matrix(
                    -math.pi / 2.0, [1.0, 0.0, 0.0]
                )
                scene.apply_transform(z_up_to_y_up)
            if not isinstance(scene, trimesh.Scene) or not scene.geometry:
                raise ValueError("The selected file contains no mesh geometry.")
            bounds = scene.bounds
            if bounds is None:
                raise ValueError("The selected model has no measurable bounds.")
            minimum = [float(v) for v in bounds[0]]
            maximum = [float(v) for v in bounds[1]]
            center = [(minimum[i] + maximum[i]) * 0.5 for i in range(3)]
            dimensions = [maximum[i] - minimum[i] for i in range(3)]
            safe_stem = (
                re.sub(r"[^A-Za-z0-9_-]+", "_", source.stem).strip("_")[:64]
                or "terrain"
            )
            destination = TERRAIN_DIR / f"{safe_stem}.glb"
            suffix_index = 2
            while destination.exists():
                destination = TERRAIN_DIR / f"{safe_stem}_{suffix_index}.glb"
                suffix_index += 1
            exported = scene.export(file_type="glb")
            if not isinstance(exported, (bytes, bytearray)):
                raise ValueError("The model converter did not produce GLB data.")
            destination.write_bytes(exported)
            base_position = [-center[0], -minimum[1], -center[2]]
            entry = {
                "title": source.stem.replace("_", " ").replace("-", " ").title(),
                "file": destination.name,
                "source_format": suffix.lstrip(".").upper(),
                "bounds": {
                    "minimum": minimum,
                    "maximum": maximum,
                    "dimensions": dimensions,
                    "center": center,
                },
                "base_position": base_position,
                "world_offset": [0.0, 0.0, 0.0],
                "yaw_deg": 0.0,
                "position": [
                    base_position[0],
                    base_position[1] - 1.42,
                    base_position[2],
                ],
                "scale": 1.0,
                "rotation_y": 0.0,
                "url": QUrl.fromLocalFile(str(destination.resolve())).toString(),
            }
            self._models.append(entry)
            self._refresh_model_selector(select_index=len(self._models) - 1)
            self._write_manifest()
            self._publish_preview_models()
            self.terrainModelsChanged.emit(self.selected_terrain_models)
            self.status.setText(
                f"IMPORTED / {destination.name} / "
                f"{dimensions[0]:.1f} × {dimensions[1]:.1f} × {dimensions[2]:.1f} MODEL UNITS"
            )
        except Exception as exc:
            message = str(exc)
            if suffix == ".fbx":
                message += " FBX conversion may require Assimp to be installed locally."
            self.status.setText(f"IMPORT FAILED / {message[:180]}")
        finally:
            self.import_button.setEnabled(True)

    def _refresh_model_selector(self, select_index=None):
        if not hasattr(self, "model_selector"):
            return
        self.model_selector.blockSignals(True)
        self.model_selector.clear()
        self.model_selector.addItems([item["title"] for item in self._models])
        if select_index is not None and self._models:
            self.model_selector.setCurrentIndex(select_index)
        self.model_selector.blockSignals(False)
        self._load_selected_transform()

    def _load_selected_transform(self, index=None):
        if not hasattr(self, "transform_fields"):
            return
        selected = self.model_selector.currentIndex()
        if selected < 0 or selected >= len(self._models):
            for field in self.transform_fields.values():
                field.setEnabled(False)
            return
        for field in self.transform_fields.values():
            field.setEnabled(True)
        item = self._models[selected]
        offset = item.get("world_offset", [0.0, 0.0, 0.0])
        values = {
            "x": offset[0],
            "y": offset[1],
            "z": offset[2],
            "scale": item.get("scale", 1.0),
            "yaw": item.get("yaw_deg", 0.0),
        }
        for key, field in self.transform_fields.items():
            field.blockSignals(True)
            field.setValue(float(values[key]))
            field.blockSignals(False)
        if hasattr(self, "web"):
            self.web.page().runJavaScript(
                f"window.selectTerrainModel && window.selectTerrainModel({selected});"
            )
        self.terrainModelsChanged.emit([item])

    def _apply_selected_transform(self):
        selected = self.model_selector.currentIndex()
        if selected < 0 or selected >= len(self._models):
            return
        item = self._models[selected]
        offset = [
            self.transform_fields["x"].value(),
            self.transform_fields["y"].value(),
            self.transform_fields["z"].value(),
        ]
        base = item.get("base_position", [0.0, -1.42, 0.0])
        item["world_offset"] = offset
        scale = self.transform_fields["scale"].value()
        item["position"] = [
            base[0] * scale + offset[0],
            base[1] * scale + offset[2] - 1.42,
            base[2] * scale - offset[1],
        ]
        item["scale"] = scale
        item["yaw_deg"] = self.transform_fields["yaw"].value()
        item["rotation_y"] = -math.radians(item["yaw_deg"])
        self._write_manifest()
        self._publish_preview_models()
        self.terrainModelsChanged.emit(self.selected_terrain_models)
        self.status.setText("TERRAIN TRANSFORM UPDATED / FLIGHT DECK SYNCHRONIZED")

    def _write_manifest(self):
        TERRAIN_DIR.mkdir(parents=True, exist_ok=True)
        persistent = [
            {key: value for key, value in item.items() if key != "url"}
            for item in self._models
            if not item.get("library_model")
        ]
        MANIFEST_PATH.write_text(json.dumps(persistent, indent=2), encoding="utf-8")
