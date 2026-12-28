"""3D human hologram stage with a live camera inset for biometric analysis."""

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import QFrame, QVBoxLayout, QWidget
from PySide6.QtWebEngineWidgets import QWebEngineView

from hud.widgets.face_camera_view import FaceCameraView


class FaceHologramView(QWidget):
    """Render the uploaded GLB as a cyan wireframe and overlay the live camera."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(600, 430)
        self.setStyleSheet("background:#04121b;border:1px solid #1a5260;")
        self.web = QWebEngineView(self)
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.web.setAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop, True)
        self.web.setStyleSheet("background:#04121b;border:0;")
        self.camera_view = FaceCameraView(self)
        self.camera_view.setMinimumSize(280, 170)
        self.camera_view.setMaximumSize(390, 235)
        self.camera_view.set_status("CAMERA STANDBY")
        self.camera_view.setStyleSheet(
            "background:#040b12;border:1px solid #38cbd0;"
        )
        self.camera_view.scan_enabled = True
        self.camera_view.landmarks_enabled = True

        scene_file = Path(__file__).resolve().parents[1] / "three" / "face_hologram.html"
        self.web.load(QUrl.fromLocalFile(str(scene_file)))

    def set_status(self, status):
        self.camera_view.set_status(status)

    def set_frame(self, image, observations, fps):
        self.camera_view.set_frame(image, observations, fps)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.web.setGeometry(self.rect())
        margin = 22
        width = min(390, max(280, int(self.width() * 0.34)))
        height = min(235, max(170, int(self.height() * 0.30)))
        self.camera_view.setGeometry(
            margin, self.height() - height - margin, width, height
        )
        self.camera_view.raise_()
