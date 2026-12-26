"""Military-style tactical radar console for AEROS."""

import math

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from hud.widgets.radar_components import (
    CircularRadar,
    CircularGauge,
    HudSection,
    MiniTrend,
    TelemetryStrip,
)


class RadarDashboardPage(QWidget):
    """Tactical PPI radar with simulated tracks and flight telemetry."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._build_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_demo_data)
        self._timer.start(500)

    def _label(self, text, color="#8dbba0", size=8, bold=True):
        label = QLabel(text)
        label.setStyleSheet(
            f"color:{color};font-size:{size}px;font-weight:{'900' if bold else '600'};"
            "letter-spacing:1px;background:transparent;"
        )
        return label

    def _build_ui(self):
        self.setObjectName("RadarDashboardPage")
        self.setStyleSheet("""
            QWidget#RadarDashboardPage { background:#03090d; }
            QLabel { background:transparent; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 12)
        root.setSpacing(8)

        header = QHBoxLayout()
        heading = QVBoxLayout()
        heading.addWidget(self._label("AEROS  /  TACTICAL RADAR SYSTEM", "#d5f5df", 18))
        heading.addWidget(
            self._label(
                "SURVEILLANCE PPI  /  AIR TRACKING  /  SENSOR FUSION", "#668b75", 8
            )
        )
        header.addLayout(heading)
        header.addStretch()
        header.addWidget(self._label("● RADAR ONLINE", "#70f5a4", 9))
        header.addSpacing(14)
        header.addWidget(
            self._label("SIMULATION  |  NOT LIVE SENSOR DATA", "#e8b86d", 8)
        )
        root.addLayout(header)

        main = QGridLayout()
        main.setHorizontalSpacing(9)
        main.setVerticalSpacing(9)
        root.addLayout(main, 1)

        scope_panel = HudSection(
            "01 / Primary surveillance scope", "PPI  ·  8.0 NM RANGE  ·  NORTH-UP"
        )
        scope_panel.setStyleSheet("""
            QFrame#RadarHudSection {
                background:#06110e;
                border:1px solid #28563e;
                border-radius:5px;
            }
        """)
        scope_top = QHBoxLayout()
        scope_top.addWidget(self._label("MODE: SEARCH", "#7df0a5"))
        scope_top.addStretch()
        scope_top.addWidget(self._label("BEARING: RELATIVE", "#7da68a"))
        scope_top.addSpacing(12)
        scope_top.addWidget(self._label("SCAN: 24 RPM", "#7da68a"))
        scope_panel.body_layout.addLayout(scope_top)
        self.radar = CircularRadar()
        scope_panel.body_layout.addWidget(self.radar, 1)
        scope_bottom = QHBoxLayout()
        scope_bottom.addWidget(self._label("OWN SHIP  ▲", "#75f2aa"))
        scope_bottom.addStretch()
        scope_bottom.addWidget(self._label("RANGE RINGS  /  2 NM INTERVAL", "#70927d"))
        scope_bottom.addStretch()
        scope_bottom.addWidget(self._label("TRACKS: 06", "#b5e9c3"))
        scope_panel.body_layout.addLayout(scope_bottom)
        main.addWidget(scope_panel, 0, 0, 2, 2)

        tracks_panel = HudSection(
            "02 / Track management", "IDENTIFIED RETURNS  ·  SIMULATED"
        )
        self.track_rows = []
        for track, bearing, range_nm, speed, state in (
            ("T01", "032°", "2.4", "084 KT", "HOSTILE?"),
            ("T02", "118°", "5.1", "112 KT", "UNKNOWN"),
            ("T03", "207°", "6.3", "046 KT", "FRIENDLY"),
            ("T04", "286°", "3.2", "091 KT", "UNKNOWN"),
            ("T05", "154°", "7.0", "063 KT", "UNKNOWN"),
            ("T06", "341°", "4.4", "078 KT", "FRIENDLY"),
        ):
            row = QVBoxLayout()
            top = QHBoxLayout()
            top.addWidget(self._label(track, "#b8f4ca", 9))
            top.addStretch()
            state_color = (
                "#f1b46c"
                if "?" in state
                else "#82dba0"
                if state == "FRIENDLY"
                else "#b5d6c0"
            )
            top.addWidget(self._label(state, state_color, 7))
            row.addLayout(top)
            row.addWidget(
                self._label(
                    f"BRG {bearing}     RNG {range_nm} NM     SPD {speed}",
                    "#779986",
                    7,
                    False,
                )
            )
            tracks_panel.body_layout.addLayout(row)
            self.track_rows.append(row)
        tracks_panel.body_layout.addStretch()
        main.addWidget(tracks_panel, 0, 2, 1, 1)

        flight_panel = HudSection("03 / Ownship telemetry", "FLIGHT STATE")
        gauges = QGridLayout()
        gauges.setSpacing(2)
        self.altitude_gauge = CircularGauge("ALT", 126, "M", 300)
        self.speed_gauge = CircularGauge("SPD", 42, "KM/H", 120)
        self.battery_gauge = CircularGauge("PWR", 86, "%", 100)
        self.signal_gauge = CircularGauge("LINK", 94, "%", 100)
        gauges.addWidget(self.altitude_gauge, 0, 0)
        gauges.addWidget(self.speed_gauge, 0, 1)
        gauges.addWidget(self.battery_gauge, 1, 0)
        gauges.addWidget(self.signal_gauge, 1, 1)
        flight_panel.body_layout.addLayout(gauges)
        main.addWidget(flight_panel, 1, 2, 1, 1)

        bottom_panel = HudSection(
            "04 / Sensor and system data", "TREND HISTORY  ·  SIMULATED STREAM"
        )
        trend_row = QHBoxLayout()
        self.altitude_trend = MiniTrend("ALTITUDE", "#70e6a0")
        self.speed_trend = MiniTrend("VELOCITY", "#8bd6b0")
        self.link_trend = MiniTrend("LINK QUALITY", "#e8bd78")
        trend_row.addWidget(self.altitude_trend, 1)
        trend_row.addWidget(self.speed_trend, 1)
        trend_row.addWidget(self.link_trend, 1)
        bottom_panel.body_layout.addLayout(trend_row)
        status = QHBoxLayout()
        self.heading_value = TelemetryStrip("Heading", "084", "DEG")
        self.vertical_value = TelemetryStrip("Vertical rate", "+1.2", "M/S")
        self.wind_value = TelemetryStrip("Wind", "08.4", "M/S")
        status.addWidget(self.heading_value)
        status.addWidget(self.vertical_value)
        status.addWidget(self.wind_value)
        bottom_panel.body_layout.addLayout(status)
        main.addWidget(bottom_panel, 2, 0, 1, 3)

        footer = QHBoxLayout()
        footer.addWidget(
            self._label("AEROS TACTICAL DISPLAY  /  PPI SURVEILLANCE", "#496c57", 7)
        )
        footer.addStretch()
        footer.addWidget(
            self._label(
                "ALL CONTACTS AND TELEMETRY ARE DEMONSTRATION DATA", "#496c57", 7
            )
        )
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
        self.heading_value.set_value(f"{(84 + int(self._phase * 3)) % 360:03d}")
        self.vertical_value.set_value(f"{1.2 + 0.5 * math.sin(self._phase):+.1f}")
        self.wind_value.set_value(f"{8.4 + 1.2 * math.sin(self._phase * 0.6):.1f}")
