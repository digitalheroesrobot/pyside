"""Central configuration page for drone platform and flight environment."""

from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class SettingsPage(QWidget):
    """Select the active GLB drone and 3D environment outside the flight deck."""

    def __init__(self, drone_viewer, map_builder, parent=None):
        super().__init__(parent)
        self.drone_viewer = drone_viewer
        self.map_builder = map_builder
        self._drone_buttons = []
        self.setObjectName("SettingsPage")
        self.setStyleSheet("""
            QWidget#SettingsPage { background:#070d14; }
            QFrame#SettingsPanel {
                background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #101d28,stop:1 #0a141d);
                border:1px solid #203b49;border-radius:10px;
            }
            QPushButton {
                text-align:left;background:#10202b;color:#c9dce4;
                border:1px solid #294451;border-radius:7px;padding:14px;
                font-size:10px;font-weight:800;letter-spacing:.5px;
            }
            QPushButton:hover { border-color:#55d9ce;background:#142e36; }
            QPushButton:checked {
                color:#79eee2;border:1px solid #55e6d8;
                background:#123638;
            }
            QComboBox {
                min-height:38px;background:#10212c;color:#e2f0f4;
                border:1px solid #315363;border-radius:5px;padding:4px 10px;
                font-size:11px;font-weight:800;
            }
            QComboBox QAbstractItemView {
                background:#10212c;color:#e2f0f4;selection-background-color:#15504d;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title = QLabel("AEROS  /  SYSTEM SETTINGS")
        title.setStyleSheet(
            "color:#72e6dc;font-size:20px;font-weight:1000;letter-spacing:2.5px;"
        )
        subtitle = QLabel("CONFIGURE THE ACTIVE VEHICLE PLATFORM AND SIMULATION WORLD")
        subtitle.setStyleSheet(
            "color:#7894a2;font-size:9px;font-weight:800;letter-spacing:1.2px;"
        )
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block)
        header.addStretch()
        root.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        root.addWidget(scroll, 1)
        content = QWidget()
        scroll.setWidget(content)
        body = QVBoxLayout(content)
        body.setContentsMargins(0, 4, 8, 8)
        body.setSpacing(14)

        drone_panel = QFrame()
        drone_panel.setObjectName("SettingsPanel")
        drone_box = QVBoxLayout(drone_panel)
        drone_box.setContentsMargins(18, 16, 18, 18)
        drone_box.setSpacing(10)
        drone_title = QLabel("01  /  DRONE PLATFORM")
        drone_title.setStyleSheet(
            "color:#e7f3f7;font-size:13px;font-weight:900;letter-spacing:1.5px;"
        )
        drone_hint = QLabel("SELECT THE AIRFRAME USED BY THE FLIGHT SIMULATION")
        drone_hint.setStyleSheet("color:#7894a2;font-size:9px;font-weight:700;")
        drone_box.addWidget(drone_title)
        drone_box.addWidget(drone_hint)
        self.drone_grid = QGridLayout()
        self.drone_grid.setSpacing(9)
        drone_box.addLayout(self.drone_grid)
        self.drone_status = QLabel("LOADING LOCAL DRONE LIBRARY")
        self.drone_status.setStyleSheet("color:#55d9ce;font-size:9px;font-weight:800;")
        drone_box.addWidget(self.drone_status)
        body.addWidget(drone_panel)

        environment_panel = QFrame()
        environment_panel.setObjectName("SettingsPanel")
        environment_box = QVBoxLayout(environment_panel)
        environment_box.setContentsMargins(18, 16, 18, 18)
        environment_box.setSpacing(10)
        environment_title = QLabel("02  /  FLIGHT ENVIRONMENT")
        environment_title.setStyleSheet(
            "color:#e7f3f7;font-size:13px;font-weight:900;letter-spacing:1.5px;"
        )
        environment_hint = QLabel("CHOOSE THE WORLD SCENE USED IN THE 3D FLIGHT VIEW")
        environment_hint.setStyleSheet("color:#7894a2;font-size:9px;font-weight:700;")
        environment_box.addWidget(environment_title)
        environment_box.addWidget(environment_hint)
        self.environment_selector = QComboBox()
        self.environment_selector.addItem("DEFAULT / OPEN FLIGHT AREA", -1)
        for index, model in enumerate(self.map_builder.terrain_models):
            self.environment_selector.addItem(model["title"], index)
        environment_box.addWidget(self.environment_selector)
        self.environment_status = QLabel("ENVIRONMENT SELECTION SYNCHRONIZED")
        self.environment_status.setStyleSheet(
            "color:#55d9ce;font-size:9px;font-weight:800;"
        )
        environment_box.addWidget(self.environment_status)
        # Connect only after all widgets used by the callback exist.
        self.environment_selector.currentIndexChanged.connect(self._select_environment)
        if self.map_builder.terrain_models:
            self.environment_selector.setCurrentIndex(1)
        body.addWidget(environment_panel)
        tracking_panel = QFrame()
        tracking_panel.setObjectName("SettingsPanel")
        tracking_box = QVBoxLayout(tracking_panel)
        tracking_box.setContentsMargins(18, 16, 18, 18)
        tracking_box.setSpacing(10)
        tracking_title = QLabel("03  /  DRONE TRACKING GRAPHIC")
        tracking_title.setStyleSheet(
            "color:#e7f3f7;font-size:13px;font-weight:900;letter-spacing:1.5px;"
        )
        tracking_hint = QLabel(
            "CHOOSE THE CENTER GRAPHIC USED BY THE LIVE DRONE TRACKING OVERLAY"
        )
        tracking_hint.setStyleSheet("color:#7894a2;font-size:9px;font-weight:700;")
        tracking_box.addWidget(tracking_title)
        tracking_box.addWidget(tracking_hint)
        self.tracking_graphic_selector = QComboBox()
        self.tracking_graphic_selector.addItem(
            "CLASSIC RETICLE / CORNER FRAME", "classic"
        )
        self.tracking_graphic_selector.addItem(
            "DIGITAL SCAN TARGET / RADIAL CROSSHAIR", "digital"
        )
        self.tracking_graphic_selector.addItem(
            "AEROS BLUE TELEMETRY / TARGET FRAME", "aeros"
        )
        self.tracking_graphic_selector.addItem(\n            "THERMAL TRACK / EO-IR SENSOR GATE", "thermal"\n        )\n        tracking_box.addWidget(self.tracking_graphic_selector)
        self.tracking_graphic_status = QLabel("CLASSIC RETICLE ACTIVE")
        self.tracking_graphic_status.setStyleSheet(
            "color:#55d9ce;font-size:9px;font-weight:800;"
        )
        tracking_box.addWidget(self.tracking_graphic_status)
        self.tracking_graphic_selector.currentIndexChanged.connect(
            self._select_tracking_graphic
        )
        body.addWidget(tracking_panel)

        self.map_builder.terrainModelsChanged.connect(self._sync_environment_options)
        body.addStretch(1)

        self._populate_drone_models(self.drone_viewer.drone_models)
        self.drone_viewer.droneModelsReady.connect(self._populate_drone_models)

    def _populate_drone_models(self, models):
        while self.drone_grid.count():
            item = self.drone_grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self._drone_buttons = []
        for index, model in enumerate(models):
            button = self._create_drone_button(index, model)
            self.drone_grid.addWidget(button, index // 3, index % 3)
            self._drone_buttons.append(button)
        if models:
            selected = min(self.drone_viewer._selected_drone_index, len(models) - 1)
            self._drone_buttons[selected].setChecked(True)
            self.drone_status.setText(
                f"ACTIVE PLATFORM  /  {models[selected]['title'].upper()}"
            )
        else:
            self.drone_status.setText("NO GLB DRONE MODELS FOUND")

    def _create_drone_button(self, index, model):
        button = QPushButton(
            f"PLATFORM  {index + 1:02d}\n{model['title'].upper()}\n{model['category']}"
        )
        button.setCheckable(True)
        button.setMinimumHeight(88)
        button.clicked.connect(lambda checked=False, i=index: self._select_drone(i))
        return button

    def _select_drone(self, index):
        self.drone_viewer.select_drone_model(index)
        for i, button in enumerate(self._drone_buttons):
            button.setChecked(i == index)
        models = self.drone_viewer.drone_models
        if 0 <= index < len(models):
            self.drone_status.setText(
                f"ACTIVE PLATFORM  /  {models[index]['title'].upper()}"
            )

    def _select_tracking_graphic(self, combo_index):
        if combo_index < 0:
            return
        style = self.tracking_graphic_selector.currentData()
        self.drone_viewer.set_tracking_graphic_style(style)
        label = self.tracking_graphic_selector.currentText().split(" / ")[0]
        self.tracking_graphic_status.setText(f"{label} ACTIVE")

    def _select_environment(self, combo_index):
        if combo_index < 0:
            return
        model_index = self.environment_selector.currentData()
        if model_index == -1:
            self.map_builder.terrainModelsChanged.emit([])
            self.environment_status.setText("DEFAULT / OPEN FLIGHT AREA ACTIVE")
        else:
            self.map_builder.select_environment(int(model_index))
            selected = self.map_builder.selected_terrain_models
            name = selected[0]["title"] if selected else "ENVIRONMENT"
            self.environment_status.setText(f"ACTIVE ENVIRONMENT  /  {name.upper()}")

    def _sync_environment_options(self, selected_models):
        selected_file = selected_models[0].get("file") if selected_models else None
        self.environment_selector.blockSignals(True)
        self.environment_selector.clear()
        self.environment_selector.addItem("DEFAULT / OPEN FLIGHT AREA", -1)
        selected_index = 0
        for index, model in enumerate(self.map_builder.terrain_models):
            self.environment_selector.addItem(model["title"], index)
            if selected_file and model.get("file") == selected_file:
                selected_index = index + 1
        self.environment_selector.setCurrentIndex(selected_index)
        self.environment_selector.blockSignals(False)
        if selected_index == 0:
            self.environment_status.setText("DEFAULT / OPEN FLIGHT AREA ACTIVE")
        else:
            self.environment_status.setText(
                f"ACTIVE ENVIRONMENT  /  {self.environment_selector.currentText().upper()}"
            )
