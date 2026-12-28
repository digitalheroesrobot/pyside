"""Tabbed live camera and 3D biometric hologram viewport."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWidgets import QTabWidget, QVBoxLayout, QWidget
from PySide6.QtWebEngineWidgets import QWebEngineView

from hud.widgets.face_camera_view import FaceCameraView


class _QuietLocalHandler(SimpleHTTPRequestHandler):
    """Serve local 3D assets without noisy per-request console output."""

    def log_message(self, format, *args):
        pass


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
        settings = self.web.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)

        # Chromium can reject ES modules loaded from file:// URLs. Serve the
        # project assets over an ephemeral loopback-only HTTP endpoint instead.
        self._project_root = Path(__file__).resolve().parents[2]
        handler = partial(
            _QuietLocalHandler,
            directory=str(self._project_root),
        )
        self._asset_server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._asset_server.daemon_threads = True
        self._asset_thread = Thread(
            target=self._asset_server.serve_forever,
            name="aeros-hologram-assets",
            daemon=True,
        )
        self._asset_thread.start()

        scene_url = (
            f"http://127.0.0.1:{self._asset_server.server_port}"
            "/hud/three/face_hologram.html"
        )
        self.web.load(QUrl(scene_url))
        self.tabs.addTab(self.web, "◇  3D HUMAN HOLOGRAM")
        self.tabs.setCurrentIndex(0)

    def set_status(self, status):
        self.camera_view.set_status(status)

    def set_frame(self, image, observations, fps):
        self.camera_view.set_frame(image, observations, fps)

    def closeEvent(self, event):
        if hasattr(self, "_asset_server"):
            self._asset_server.shutdown()
            self._asset_server.server_close()
        super().closeEvent(event)
