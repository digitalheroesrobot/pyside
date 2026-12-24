import sys
from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget
from hud.pages.drone_command import DroneCommandPage
from hud.pages.mission_navigation import MissionNavigationPage
from hud.pages.pilot_environment import PilotEnvironmentPage
from hud.theme import APP_QSS


class AerosHudWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AEROS // UNMANNED FLIGHT SYSTEM")
        self.resize(1800, 1050)
        self.setMinimumSize(1280, 820)
        tabs = QTabWidget()
        tabs.addTab(DroneCommandPage(), "01  DRONE COMMAND")
        tabs.addTab(MissionNavigationPage(), "02  MISSION & NAVIGATION")
        tabs.addTab(PilotEnvironmentPage(), "03  PILOT & ENVIRONMENT")
        self.setCentralWidget(tabs)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("AEROS HUD")
    app.setStyleSheet(APP_QSS)
    window = AerosHudWindow()
    window.show()
    sys.exit(app.exec())
