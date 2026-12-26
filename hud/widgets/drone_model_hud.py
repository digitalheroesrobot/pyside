"""Three.js HUD renderer for the currently selected GLB airframe."""

import json

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

try:
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    QWebEngineSettings = None
    QWebEngineView = None

from hud.components import PROJECT_ROOT


class DroneModelHudView(QFrame):
    """Render the exact selected GLB as a rotating, geometry-only HUD model."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._models = []
        self._selected_index = 0
        self.setMinimumSize(420, 350)
        self.setObjectName("DroneModelHudView")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(
            "QFrame#DroneModelHudView{background:transparent;border:0;}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        if QWebEngineView is None:
            fallback = QLabel(
                "QtWebEngine is required to render the selected GLB airframe."
            )
            fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
            fallback.setStyleSheet("color:#f1c76b;padding:20px;")
            layout.addWidget(fallback)
            return
        self.web = QWebEngineView(self)
        self.web.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.web.setStyleSheet("background:transparent;border:0;")
        self.web.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        settings = self.web.settings()
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True
        )
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False
        )
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        self.web.setStyleSheet("background:transparent;border:0;")
        layout.addWidget(self.web, 1)
        self.web.loadFinished.connect(self._on_ready)
        html_path = PROJECT_ROOT / "hud" / "three" / "drone_status_viewer.html"
        self.web.load(QUrl.fromLocalFile(str(html_path)))

    def set_models(self, models, selected_index=0):
        self._models = [dict(item) for item in models or []]
        self._selected_index = int(selected_index) if self._models else 0
        self._publish()

    def set_selected_model(self, index):
        if not self._models or not 0 <= int(index) < len(self._models):
            return
        self._selected_index = int(index)
        if hasattr(self, "web"):
            self.web.page().runJavaScript(
                f"window.setSelectedAirframe && window.setSelectedAirframe({self._selected_index});"
            )

    def _on_ready(self, ok):
        if ok:
            self._publish()

    def _publish(self):
        if not hasattr(self, "web"):
            return
        payload = json.dumps(self._models, ensure_ascii=True)
        self.web.page().runJavaScript(
            "window.setAirframeModels && "
            f"window.setAirframeModels({payload},{self._selected_index});"
        )
