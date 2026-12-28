"""Live camera viewport for biometric monitoring."""

from PySide6.QtWidgets import QVBoxLayout, QWidget

from hud.widgets.face_camera_view import FaceCameraView


class FaceHologramView(QWidget):
    """Display the live camera without the optional 3D model workspace."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(600, 430)
        self.setStyleSheet("QWidget { background:#04121b; color:#8debe8; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.camera_view = FaceCameraView(self)
        self.camera_view.setMinimumSize(520, 390)
        self.camera_view.set_status("CAMERA STANDBY")
        self.camera_view.scan_enabled = True
        self.camera_view.landmarks_enabled = True
        layout.addWidget(self.camera_view)

    def set_status(self, status):
        self.camera_view.set_status(status)

    def set_frame(self, image, observations, fps):
        self.camera_view.set_frame(image, observations, fps)
