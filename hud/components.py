"""Reusable, project-independent PySide6 HUD widgets."""

import json
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
)

try:
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView

    WEBENGINE_AVAILABLE = True
except ImportError:
    QWebEngineView = None
    QWebEngineSettings = None
    WEBENGINE_AVAILABLE = False

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DRONE_GLB_DIR = PROJECT_ROOT / "models" / "drone" / "glb"
VIEWER_HTML = Path(__file__).resolve().parent / "three" / "viewer.html"


class HudButton(QPushButton):
    """Reusable action button. variant: default, primary, or danger."""

    def __init__(self, text, variant="default", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName(
            {"primary": "PrimaryButton", "danger": "DangerButton"}.get(variant, "")
        )


class StatusPill(QLabel):
    """Reusable compact connection/health indicator."""

    COLORS = {
        "online": ("#123b38", "#55e5d5"),
        "warning": ("#40351c", "#f1c76b"),
        "offline": ("#3e2028", "#f17d8d"),
        "neutral": ("#1b2a35", "#a8bfcc"),
    }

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


class Drone3DView(QFrame):
    """3D drone renderer controlled by the dedicated Settings page."""

    droneModelsReady = Signal(list)
    droneSelectionChanged = Signal(int)

    CATEGORY_LABELS = {
        "cinema-octocopter": "CINEMA / HEAVY-LIFT OCTOCOPTER",
        "coaxial-x8-drone": "COAXIAL / INDUSTRIAL MULTIROTOR",
        "crop-spraying-drone": "AGRICULTURE / SPRAYING PLATFORM",
        "delivery-drone": "LOGISTICS / CARGO PLATFORM",
        "flying-wing-mapping-drone": "MAPPING / FIXED-WING UAV",
        "folding-camera-drone": "AERIAL IMAGING / FOLDABLE UAV",
        "fpv-racing-drone": "FPV / HIGH-AGILITY QUADCOPTER",
        "mini-toy-drone": "COMPACT / MICRO QUADCOPTER",
        "vtol-fixed-wing-drone": "VTOL / HYBRID FIXED-WING UAV",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Panel")
        self._terrain_models = []
        self._drone_models = self._discover_models()
        self._selected_drone_index = 0
        self._tracking_graphic_style = "classic"
        self._flight_state = {
            "armed": False,
            "throttle": 0.42,
            "altitude": 0.0,
            "forward": 0.0,
            "lateral": 0.0,
            "yaw": 127.0,
        }
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        if not WEBENGINE_AVAILABLE:
            fallback = QLabel(
                "3D GLB VIEWER REQUIRES PYSide6 QtWebEngine.\\n"
                "Install project requirements and restart the application."
            )
            fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
            fallback.setStyleSheet("color:#f1c76b;padding:30px;font-weight:700;")
            layout.addWidget(fallback, 1)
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
        layout.addWidget(self.web, 1)

        if not VIEWER_HTML.is_file():
            self._show_error(f"3D viewer file not found: {VIEWER_HTML}")
            return
        self.web.loadFinished.connect(self._on_viewer_ready)
        self.web.load(QUrl.fromLocalFile(str(VIEWER_HTML)))

    @property
    def drone_models(self):
        return [dict(item) for item in self._drone_models]

    def select_drone_model(self, index):
        if not 0 <= index < len(self._drone_models):
            return
        self._selected_drone_index = index
        if WEBENGINE_AVAILABLE and hasattr(self, "web"):
            self.web.page().runJavaScript(
                f"window.selectDroneModel && window.selectDroneModel({index});"
            )
        self.droneSelectionChanged.emit(index)

    def set_tracking_graphic_style(self, style):
        """Select a reusable tracking graphic in the 3D viewer."""
        self._tracking_graphic_style = (
            style if style in {"classic", "digital", "aeros"} else "classic"
        )
        if WEBENGINE_AVAILABLE and hasattr(self, "web"):
            payload = json.dumps(self._tracking_graphic_style)
            self.web.page().runJavaScript(
                "window.__aerosSetTrackingGraphic && "
                f"window.__aerosSetTrackingGraphic({payload});"
            )

    def set_flight_state(self, state):
        """Queue the latest flight state; the page bridge is safe before module startup."""
        self._flight_state.update(state)
        if WEBENGINE_AVAILABLE and hasattr(self, "web"):
            payload = json.dumps(self._flight_state, ensure_ascii=True)
            self.web.page().runJavaScript(
                f"window.setFlightState && window.setFlightState({payload});"
            )

    def set_terrain_models(self, models):
        """Publish local terrain assets to the viewer without touching flight state."""
        self._terrain_models = list(models or [])
        self._publish_terrain_models()

    def _publish_terrain_models(self):
        if WEBENGINE_AVAILABLE and hasattr(self, "web"):
            payload = json.dumps(self._terrain_models, ensure_ascii=True)
            self.web.page().runJavaScript(
                f"window.setTerrainModels && window.setTerrainModels({payload});"
            )

    def _discover_models(self):
        DRONE_GLB_DIR.mkdir(parents=True, exist_ok=True)
        models = []
        for path in sorted(
            DRONE_GLB_DIR.glob("*.glb"), key=lambda item: item.name.lower()
        ):
            if path.stem.lower().endswith("(1)"):
                continue
            key = path.stem.lower().replace(" ", "-")
            title = (
                path.stem.replace("-", " ")
                .replace("_", " ")
                .replace("(1)", "")
                .strip()
                .title()
            )
            models.append(
                {
                    "title": title,
                    "category": self.CATEGORY_LABELS.get(
                        key, "UNMANNED AERIAL VEHICLE"
                    ),
                    "url": QUrl.fromLocalFile(str(path.resolve())).toString(),
                }
            )
        return models

    def _on_viewer_ready(self, ok):
        if not ok:
            self._show_error("Unable to load the local 3D viewer.")
            return
        payload = json.dumps(self._drone_models, ensure_ascii=True)
        self.web.page().runJavaScript(
            f"window.selectDroneModel && window.selectDroneModel({self._selected_drone_index});"
            f"window.setDroneModels({payload});"
            f"window.__aerosSetTrackingGraphic && "
            f"window.__aerosSetTrackingGraphic({json.dumps(self._tracking_graphic_style)});"
        )
        self.droneModelsReady.emit(self.drone_models)
        self.set_flight_state(self._flight_state)
        self._publish_terrain_models()

    def _show_error(self, message):
        label = QLabel(message)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("color:#f1c76b;padding:24px;font-weight:700;")
        self.layout().addWidget(label)
