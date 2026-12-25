"""Offline 3D terrain model importer and Flight Deck handoff."""

import json
import re
from pathlib import Path

from PySide6.QtCore import QUrl, Qt, Signal
from PySide6.QtWidgets import (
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
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    QWebEngineSettings = None
    QWebEngineView = None

PAGE_DIR = Path(__file__).resolve().parents[1]
MAP_BUILDER_HTML = PAGE_DIR / "three" / "map_builder.html"
TERRAIN_DIR = PAGE_DIR / "models" / "terrain"
MANIFEST_PATH = TERRAIN_DIR / "terrain_manifest.json"
SUPPORTED_FORMATS = {".glb", ".gltf", ".obj", ".fbx", ".stl"}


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
        models = []
        for path in sorted(TERRAIN_DIR.glob("*.glb"), key=lambda p: p.name.lower()):
            item = by_file.get(path.name, {})
            models.append(
                {
                    "title": item.get(
                        "title", path.stem.replace("_", " ").replace("-", " ").title()
                    ),
                    "file": path.name,
                    "url": QUrl.fromLocalFile(str(path.resolve())).toString(),
                    "bounds": item.get("bounds", {}),
                    "source_format": item.get("source_format", "GLB"),
                    "position": item.get("position", [0.0, -1.42, 0.0]),
                    "scale": item.get("scale", 1.0),
                    "rotation_y": item.get("rotation_y", 0.0),
                }
            )
        return models

    def _on_page_ready(self, ok):
        if not ok:
            self.status.setText("3D PREVIEW PAGE LOAD FAILED")
            return
        self._publish_preview_models()

    def _publish_preview_models(self):
        if hasattr(self, "web"):
            payload = json.dumps(self._models, ensure_ascii=True)
            self.web.page().runJavaScript(f"window.setTerrainModels({payload});")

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
            scene = trimesh.load(str(source), force="scene", process=False)
            if isinstance(scene, trimesh.Trimesh):
                scene = trimesh.Scene(scene)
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
                "position": [-center[0], -1.42 - minimum[1], -center[2]],
                "scale": 1.0,
                "rotation_y": 0.0,
                "url": QUrl.fromLocalFile(str(destination.resolve())).toString(),
            }
            self._models.append(entry)
            self._write_manifest()
            self._publish_preview_models()
            self.terrainModelsChanged.emit(self.terrain_models)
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

    def _write_manifest(self):
        TERRAIN_DIR.mkdir(parents=True, exist_ok=True)
        persistent = [
            {key: value for key, value in item.items() if key != "url"}
            for item in self._models
        ]
        MANIFEST_PATH.write_text(json.dumps(persistent, indent=2), encoding="utf-8")
