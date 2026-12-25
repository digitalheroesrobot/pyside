"""Offline 2D image to 3D map builder page."""

from pathlib import Path

from PySide6.QtCore import QUrl, Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

try:
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    QWebEngineSettings = None
    QWebEngineView = None


MAP_BUILDER_HTML = Path(__file__).resolve().parents[1] / "three" / "map_builder.html"


class MapBuilderPage(QWidget):
    """Build a local textured 3D surface from a user-selected map image."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("MapBuilderPage")
        self.setStyleSheet("QWidget#MapBuilderPage { background:#071018; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        if QWebEngineView is None:
            message = QLabel(
                "3D MAP BUILDER REQUIRES PYSide6 QtWebEngine. "
                "Install the project requirements and restart."
            )
            message.setWordWrap(True)
            message.setStyleSheet(
                "color:#f1c76b;background:#071018;padding:32px;font-weight:700;"
            )
            layout.addWidget(message)
            return

        if not MAP_BUILDER_HTML.is_file():
            message = QLabel(f"3D Map Builder page not found: {MAP_BUILDER_HTML}")
            message.setWordWrap(True)
            message.setStyleSheet(
                "color:#f1c76b;background:#071018;padding:32px;font-weight:700;"
            )
            layout.addWidget(message)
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
        self.web.load(QUrl.fromLocalFile(str(MAP_BUILDER_HTML)))
