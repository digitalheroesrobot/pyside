"""Dark radar and circular telemetry dashboard built from reusable HUD widgets."""

import math

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from hud.widgets.radar_components import (
    CircularRadar,
    CircularGauge,
    HudSection,
    MiniTrend,
    TelemetryStrip,
)


class RadarDashboardPage(QWidget):
    """Standalone radar dashboard demonstration page."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._build_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_demo_data)
        self._timer.start(500)

    def _build_ui(self):
        self.setObjectName("RadarDashboardPage")
        self.setStyleSheet("""
            QWidget#RadarDashboardPage { background:#050c13; }
            QLabel { background:transparent; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(17, 13, 17, 14)
        root.setSpacing(10)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("AEROS  /  RADAR COMMAND")
        title.setStyleSheet(
            "color:#dff8fb;font-size:20px;font-weight:1000;letter-spacing:3px;"
        )
        subtitle = QLabel("MULTI-SENSOR SITUATIONAL AWARENESS  /  TACTICAL TELEMETRY")
        subtitle.setStyleSheet(
            "color:#628596;font-size:8px;font-weight:800;letter-spacing:1.3px;"
        )
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.system_state = QLabel("●  SYSTEM NOMINAL")
        self.system_state.setStyleSheet(
            "color:#62f5d0;font-size:9px;font-weight:900;letter-spacing:1px;"
        )
        header.addWidget(self.system_state)
        root.addLayout(header)

        main = QGridLayout()
        main.setHorizontalSpacing(10)
        main.setVerticalSpacing(10)
        root.addLayout(main, 1)

        radar_panel = HudSection(
            "01 / Primary radar", "360° perimeter scan  ·  simulated contacts"
        )
        self.radar = CircularRadar()
        radar_panel.body_layout.addWidget(self.radar, 1)
        radar_meta = QHBoxLayout()
        self.contact_count = TelemetryStrip("Contacts", "06", "TRACKS")
        self.scan_rate = TelemetryStrip("Scan rate", "24", "RPM")
        radar_meta.addWidget(self.contact_count)
        radar_meta.addWidget(self.scan_rate)
        radar_panel.body_layout.addLayout(radar_meta)
        main.addWidget(radar_panel, 0, 0, 2, 1)

        overview_panel = HudSection("02 / Flight telemetry", "Live instrument summary")
        gauge_grid = QGridLayout()
        gauge_grid.setSpacing(3)
        self.altitude_gauge = CircularGauge("ALTITUDE", 126, "M", 300)
        self.speed_gauge = CircularGauge("GROUND SPEED", 42, "KM/H", 120)
        self.battery_gauge = CircularGauge("BATTERY", 86, "%", 100)
        self.signal_gauge = CircularGauge("LINK QUALITY", 94, "%", 100)
        gauge_grid.addWidget(self.altitude_gauge, 0, 0)
        gauge_grid.addWidget(self.speed_gauge, 0, 1)
        gauge_grid.addWidget(self.battery_gauge, 1, 0)
        gauge_grid.addWidget(self.signal_gauge, 1, 1)
        overview_panel.body_layout.addLayout(gauge_grid)
        main.addWidget(overview_panel, 0, 1, 2, 1)

        status_panel = HudSection("03 / System status", "Vehicle and sensor network")
        self.status_rows = []
        for label, value, unit in (
            ("Heading", "084", "DEG"),
            ("Vertical rate", "+1.2", "M/S"),
            ("Wind", "08.4", "M/S"),
            ("GPS satellites", "17", "FIX"),
            ("Radio link", "STABLE", ""),
        ):
            strip = TelemetryStrip(label, value, unit)
            status_panel.body_layout.addWidget(strip)
            self.status_rows.append(strip)
        status_panel.body_layout.addStretch()
        main.addWidget(status_panel, 0, 2)

        trends_panel = HudSection(
            "04 / Signal history", "Normalized sensor stream  ·  rolling sample window"
        )
        trends = QHBoxLayout()
        self.altitude_trend = MiniTrend("ALTITUDE PROFILE", "#55eaff")
        self.speed_trend = MiniTrend("VELOCITY PROFILE", "#62f5d0")
        self.link_trend = MiniTrend("LINK QUALITY", "#ffbd65")
        trends.addWidget(self.altitude_trend, 1)
        trends.addWidget(self.speed_trend, 1)
        trends.addWidget(self.link_trend, 1)
        trends_panel.body_layout.addLayout(trends)
        main.addWidget(trends_panel, 2, 0, 1, 3)

        footer = QHBoxLayout()
        footer_left = QLabel("AEROS SENSOR FUSION  /  DEMONSTRATION DATA")
        footer_left.setStyleSheet(
            "color:#4e7181;font-size:8px;font-weight:800;letter-spacing:1px;"
        )
        footer_right = QLabel(
            "RADAR SCOPE  ·  CIRCULAR INSTRUMENTS  ·  TELEMETRY STREAM"
        )
        footer_right.setStyleSheet(
            "color:#4e7181;font-size:8px;font-weight:800;letter-spacing:1px;"
        )
        footer.addWidget(footer_left)
        footer.addStretch()
        footer.addWidget(footer_right)
        root.addLayout(footer)

    def _update_demo_data(self):
        self._phase += 0.12
        altitude = 126 + 18 * math.sin(self._phase * 0.7)
        speed = 42 + 12 * math.sin(self._phase)
        battery = max(0, 86 - self._phase * 0.08)
        link = 92 + 5 * math.sin(self._phase * 0.45)
        self.altitude_gauge.set_value(altitude)
        self.speed_gauge.set_value(speed)
        self.battery_gauge.set_value(battery)
        self.signal_gauge.set_value(link)
        self.altitude_trend.add_sample(altitude / 300)
        self.speed_trend.add_sample(speed / 120)
        self.link_trend.add_sample(link / 100)
        self.status_rows[0].set_value(f"{(84 + int(self._phase * 3)) % 360:03d}")
        self.status_rows[1].set_value(f"{1.2 + 0.5 * math.sin(self._phase):+.1f}")
        self.status_rows[2].set_value(f"{8.4 + 1.2 * math.sin(self._phase * 0.6):.1f}")
