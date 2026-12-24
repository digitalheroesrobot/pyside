import sys
from PySide6.QtWidgets import QApplication
from hud.drone_control import DroneControlPage
from hud.theme import APP_QSS

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("AEROS HUD")
    app.setStyleSheet(APP_QSS)
    window = DroneControlPage()
    window.show()
    sys.exit(app.exec())
