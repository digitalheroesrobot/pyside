"""Operator-console style air-surveillance radar display."""

import math

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from hud.widgets.radar_components import CircularRadar


class RadarDashboardPage(QWidget):
    """Military-inspired surveillance console with a large PPI scope."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._build_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_demo_data)
        self._timer.start(500)

    def _label(self, text, color="#83bd91", size=8, bold=True):
        label = QLabel(text)
        label.setStyleSheet(
            f"color:{color};font-size:{size}px;font-weight:{'900' if bold else '500'};"
            "letter-spacing:1px;background:transparent;"
        )
        return label

    def _panel(self, title, subtitle=None):
        panel = QFrame()
        panel.setStyleSheet(
            "QFrame{background:#080f0c;border:1px solid #35513b;border-radius:2px;}"
        )
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 8, 10, 9)
        layout.setSpacing(7)
        heading = QHBoxLayout()
        heading.addWidget(self._label(title, "#c4e3c7", 9))
        heading.addStretch()
        heading.addWidget(self._label("● ACTIVE", "#75c98a", 7))
        layout.addLayout(heading)
        if subtitle:
            layout.addWidget(self._label(subtitle, "#688a6d", 7, False))
        return panel, layout

    def _metric(self, title, value, unit=""):
        cell = QFrame()
        cell.setStyleSheet("QFrame{background:#0b1710;border:1px solid #29442f;}")
        layout = QVBoxLayout(cell)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(2)
        layout.addWidget(self._label(title, "#75977b", 7))
        line = QHBoxLayout()
        value_label = self._label(value, "#d0f0cf", 16)
        line.addWidget(value_label)
        line.addStretch()
        line.addWidget(self._label(unit, "#83a889", 7))
        layout.addLayout(line)
        return cell, value_label

    def _build_ui(self):
        self.setObjectName("RadarDashboardPage")
        self.setStyleSheet("""
            QWidget#RadarDashboardPage { background:#030805; }
            QLabel { background:transparent; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 9)
        root.setSpacing(7)

        # Instrument-console header.
        header = QHBoxLayout()
        title_stack = QVBoxLayout()
        title_stack.setSpacing(2)
        title_stack.addWidget(
            self._label("AEROS  /  AIR SURVEILLANCE RADAR", "#d7f0d4", 16)
        )
        title_stack.addWidget(
            self._label(
                "TACTICAL OPERATIONS DISPLAY     PPI / 360 DEG     NORTH-UP",
                "#719578",
                7,
                False,
            )
        )
        header.addLayout(title_stack)
        header.addStretch()
        header.addWidget(self._label("RADAR SET 01", "#a8c7a8", 8))
        header.addSpacing(16)
        header.addWidget(self._label("● TX/RX NORMAL", "#78d58c", 8))
        header.addSpacing(16)
        header.addWidget(self._label("SIMULATED FEED", "#e5bd75", 8))
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(8)
        root.addLayout(body, 1)

        # Main CRT / PPI scope, deliberately dominant.
        scope_panel, scope_layout = self._panel(
            "PRIMARY RADAR  /  PLAN POSITION INDICATOR",
            "SEARCH MODE     RANGE 08 NM     BEARING 000-359 DEG     DISPLAY INTENSITY 72%",
        )
        scope_panel.setStyleSheet(
            "QFrame{background:#050b07;border:2px solid #53644b;border-radius:3px;}"
        )
        scope_info = QHBoxLayout()
        scope_info.addWidget(self._label("RANGE: 08 NM", "#a2c99f", 7))
        scope_info.addStretch()
        scope_info.addWidget(self._label("GAIN:  AUTO", "#a2c99f", 7))
        scope_info.addStretch()
        scope_info.addWidget(self._label("CLUTTER: LOW", "#a2c99f", 7))
        scope_layout.addLayout(scope_info)
        self.radar = CircularRadar()
        self.radar.setMinimumSize(440, 440)
        scope_layout.addWidget(self.radar, 1)
        scope_footer = QHBoxLayout()
        scope_footer.addWidget(self._label("OWN POSITION  ▲", "#8be5a0", 7))
        scope_footer.addStretch()
        scope_footer.addWidget(self._label("RINGS: 2 NM / RING", "#77977b", 7))
        scope_footer.addStretch()
        scope_footer.addWidget(self._label("CONTACTS: 06", "#c4e3c7", 7))
        scope_layout.addLayout(scope_footer)
        body.addWidget(scope_panel, 7)

        # Operator console: contact list, equipment controls and ownship data.
        side = QVBoxLayout()
        side.setSpacing(8)
        body.addLayout(side, 3)

        tracks_panel, tracks_layout = self._panel(
            "AIR TRACKS  /  PLOT SUMMARY",
            "TRACK NO.     BEARING       RANGE       SPEED       IFF",
        )
        self.track_values = []
        for track, bearing, rng, speed, iff, color in (
            ("T01", "032", "2.4", "084", "UNK", "#e5bd75"),
            ("T02", "118", "5.1", "112", "UNK", "#e5bd75"),
            ("T03", "207", "6.3", "046", "FR", "#82d99a"),
            ("T04", "286", "3.2", "091", "UNK", "#e5bd75"),
            ("T05", "154", "7.0", "063", "UNK", "#e5bd75"),
            ("T06", "341", "4.4", "078", "FR", "#82d99a"),
        ):
            row = QFrame()
            row.setStyleSheet(
                "QFrame{background:#0b1710;border-bottom:1px solid #263d2a;}"
            )
            cells = QHBoxLayout(row)
            cells.setContentsMargins(5, 5, 5, 5)
            cells.setSpacing(3)
            cells.addWidget(self._label(track, "#c6e5c7", 8))
            cells.addStretch()
            cells.addWidget(self._label(bearing + "°", "#a6c7a6", 8))
            cells.addSpacing(5)
            cells.addWidget(self._label(rng, "#a6c7a6", 8))
            cells.addSpacing(5)
            cells.addWidget(self._label(speed, "#a6c7a6", 8))
            cells.addSpacing(5)
            cells.addWidget(self._label(iff, color, 8))
            tracks_layout.addWidget(row)
            self.track_values.append(row)
        side.addWidget(tracks_panel, 5)

        controls_panel, controls_layout = self._panel(
            "RADAR CONTROL", "OPERATOR SETTINGS  /  SIMULATED PANEL"
        )
        for left, right in (
            ("OPERATING MODE", "SEARCH"),
            ("SCAN RATE", "24 RPM"),
            ("RANGE SCALE", "08 NM"),
            ("AZIMUTH", "360°"),
            ("VIDEO GAIN", "AUTO"),
            ("SEA / GROUND CLUTTER", "LOW"),
            ("IFF INTERROGATOR", "STANDBY"),
        ):
            line = QHBoxLayout()
            line.addWidget(self._label(left, "#77977b", 7))
            line.addStretch()
            line.addWidget(self._label(right, "#c0dfbd", 7))
            controls_layout.addLayout(line)
        side.addWidget(controls_panel, 4)

        # Bottom readout strip.
        footer_panel, footer_layout = self._panel("OWNSHIP / SYSTEM READOUT")
        metric_row = QHBoxLayout()
        self.heading_cell, self.heading_value = self._metric("HEADING", "084", "DEG")
        self.altitude_cell, self.altitude_value = self._metric("ALTITUDE", "126", "M")
        self.speed_cell, self.speed_value = self._metric("GROUND SPEED", "042", "KM/H")
        self.link_cell, self.link_value = self._metric("DATA LINK", "94", "%")
        for cell in (
            self.heading_cell,
            self.altitude_cell,
            self.speed_cell,
            self.link_cell,
        ):
            metric_row.addWidget(cell, 1)
        footer_layout.addLayout(metric_row)
        root.addWidget(footer_panel)

        note = self._label(
            "AEROS SURVEILLANCE CONSOLE   /   DEMONSTRATION CONTACTS - NOT CONNECTED TO A LIVE RADAR",
            "#58745d",
            7,
            False,
        )
        root.addWidget(note)

    def _update_demo_data(self):
        self._phase += 0.12
        self.heading_value.setText(f"{(84 + int(self._phase * 3)) % 360:03d}")
        self.altitude_value.setText(f"{126 + 18 * math.sin(self._phase * 0.7):.0f}")
        self.speed_value.setText(f"{42 + 12 * math.sin(self._phase):.0f}")
        self.link_value.setText(f"{92 + 5 * math.sin(self._phase * 0.45):.0f}")
