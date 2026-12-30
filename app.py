import os
import sys

# Configure Qt WebEngine's Chromium renderer before importing/initializing Qt.
# Keep ANGLE enabled for WebGL while selecting Vulkan for rendering.
_vulkan_flags = "--use-gl=angle --enable-features=Vulkan --use-vulkan=native"
_existing_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "").strip()
if _vulkan_flags not in _existing_flags:
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        f"{_existing_flags} {_vulkan_flags}".strip()
    )

from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget
from hud.pages.drone_command import DroneCommandPage
from hud.pages.mission_navigation import MissionNavigationPage
from hud.pages.pilot_environment import PilotEnvironmentPage
from hud.pages.map_builder import MapBuilderPage
from hud.pages.settings import SettingsPage
from hud.pages.radar_dashboard import RadarDashboardPage
from hud.pages.drone_status import DroneStatusPage
from hud.pages.vision import VisionPage
from hud.pages.vehicle_surveillance import VehicleSurveillancePage
from hud.pages.video_to_3d import VideoTo3DPage
from hud.theme import APP_QSS


class AerosHudWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AEROS // FLIGHT DECK")
        self.resize(1920, 1080)
        self.setMinimumSize(1360, 860)
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.setMovable(False)

        self.drone_page = DroneCommandPage()
        self.map_builder_page = MapBuilderPage()
        self.map_builder_page.terrainModelsChanged.connect(
            self.drone_page.viewer.set_terrain_models
        )
        self.drone_page.viewer.set_terrain_models(
            self.map_builder_page.selected_terrain_models
        )

        tabs.addTab(self.drone_page, "01  FLIGHT DECK")
        tabs.addTab(MissionNavigationPage(), "02  MISSION MAP")
        tabs.addTab(PilotEnvironmentPage(), "03  PILOT & AIRSPACE")
        self.settings_page = SettingsPage(self.drone_page.viewer, self.map_builder_page)
        tabs.addTab(self.settings_page, "04  SETTINGS")
        tabs.addTab(self.map_builder_page, "05  3D TERRAIN IMPORTER")
        tabs.addTab(RadarDashboardPage(), "06  RADAR DASHBOARD")
        tabs.addTab(DroneStatusPage(self.drone_page), "07  DRONE STATUS")
        tabs.addTab(VisionPage(), "08  VISION HUD")
        tabs.addTab(VehicleSurveillancePage(), "09  VEHICLE SURVEILLANCE")
        tabs.addTab(VideoTo3DPage(), "10  VIDEO-TO-3D")
        self.setCentralWidget(tabs)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("AEROS HUD")
    app.setStyleSheet(APP_QSS)
    window = AerosHudWindow()
    window.show()
    sys.exit(app.exec())
