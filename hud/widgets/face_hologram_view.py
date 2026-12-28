"""Tabbed live camera and 3D biometric hologram viewport."""

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWidgets import QTabWidget, QVBoxLayout, QWidget
from PySide6.QtWebEngineWidgets import QWebEngineView

from hud.widgets.face_camera_view import FaceCameraView


class FaceHologramView(QWidget):
    """Switch the central workspace between the real camera and 3D subject."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(600, 430)
        self.setStyleSheet(
            "QWidget { background:#04121b; color:#8debe8; }"
            "QTabWidget::pane { border:1px solid #1a5260; background:#04121b; }"
            "QTabBar::tab { background:#091b27; color:#7295a5; "
            "border:1px solid #1a5260; padding:10px 22px; "
            "font-size:9px; font-weight:900; letter-spacing:1px; "
            "min-width:150px; }"
            "QTabBar::tab:selected { color:#76fff0; background:#10313b; "
            "border-bottom:2px solid #54e5d8; }"
            "QTabBar::tab:hover { color:#d8ffff; background:#123441; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.tabs = QTabWidget(self)
        self.tabs.setDocumentMode(True)
        self.tabs.setMovable(False)
        layout.addWidget(self.tabs)

        self.camera_view = FaceCameraView(self)
        self.camera_view.setMinimumSize(520, 390)
        self.camera_view.set_status("CAMERA STANDBY")
        self.camera_view.scan_enabled = True
        self.camera_view.landmarks_enabled = True
        self.tabs.addTab(self.camera_view, "◉  LIVE CAMERA")

        self.web = QWebEngineView(self)
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.web.setStyleSheet("background:#04121b;border:0;")
        self.web.page().setBackgroundColor(QColor(0, 0, 0, 0))
        settings = self.web.settings()
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True
        )
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False
        )
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)

        # Use the exact same local-file loading path as DroneModelHudView.
        scene_file = (
            Path(__file__).resolve().parents[1] / "three" / "face_hologram.html"
        )
        self.web.load(QUrl.fromLocalFile(str(scene_file)))
        self.tabs.addTab(self.web, "◇  3D HUMAN HOLOGRAM")
        self.tabs.setCurrentIndex(0)

    def set_status(self, status):
        self.camera_view.set_status(status)

    def set_frame(self, image, observations, fps):
        self.camera_view.set_frame(image, observations, fps)
