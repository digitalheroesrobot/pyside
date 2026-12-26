"""AEROS command and control center with a replaceable telemetry input boundary.

The built-in provider is explicitly simulated. Real integrations should call
set_snapshot() with the same normalized snapshot schema; UI widgets do not
generate or own hardware commands.
"""

import math
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QBrush, QPolygonF
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class TacticalOverview(QWidget):
    """Top-down situational display for normalized asset snapshots."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.assets = []
        self.selected_id = None
        self.setMinimumHeight(350)

    def set_state(self, assets, selected_id=None):
        self.assets = list(assets or [])
        self.selected_id = selected_id
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = self.rect()
        painter.fillRect(bounds, QColor("#06121b"))
        w, h = bounds.width(), bounds.height()
        grid_pen = QPen(QColor("#163442"), 1, Qt.PenStyle.DotLine)
        painter.setPen(grid_pen)
        step = 34
        for x in range(0, w, step):
            painter.drawLine(x, 0, x, h)
        for y in range(0, h, step):
            painter.drawLine(0, y, w, y)

        painter.setPen(QPen(QColor("#285064"), 1))
        margin = 20
        painter.drawRect(margin, margin, max(1, w - 2 * margin), max(1, h - 2 * margin))
        painter.setPen(QPen(QColor("#527a8a"), 1))
        painter.setFont(QFont("DejaVu Sans", 7, QFont.Weight.Bold))
        painter.drawText(28, 36, "THEATER GRID  /  LOCAL XY")
        painter.drawText(w - 120, h - 13, "SIM COORDINATES")

        # Subtle range rings around the operational center.
        cx, cy = w * 0.5, h * 0.53
        painter.setPen(QPen(QColor("#1c4657"), 1, Qt.PenStyle.DashLine))
        for radius in (42, 84, 126):
            painter.drawEllipse(QPointF(cx, cy), radius, radius)
        painter.drawLine(int(cx - 145), int(cy), int(cx + 145), int(cy))
        painter.drawLine(int(cx), int(cy - 145), int(cx), int(cy + 145))

        palette = {
            "NOMINAL": QColor("#58e6c1"),
            "ACTIVE": QColor("#58d9f4"),
            "CAUTION": QColor("#ffc36a"),
            "OFFLINE": QColor("#ff6578"),
        }
        for asset in self.assets:
            # Normalized x/y are in meters; map to a stable theater projection.
            px = (
                margin
                + 35
                + (float(asset.get("x", 0.0)) % 1000)
                / 1000
                * max(1, w - 2 * (margin + 35))
            )
            py = (
                h
                - margin
                - 35
                - (float(asset.get("y", 0.0)) % 700)
                / 700
                * max(1, h - 2 * (margin + 35))
            )
            color = palette.get(
                str(asset.get("status", "NOMINAL")).upper(), palette["NOMINAL"]
            )
            selected = asset.get("id") == self.selected_id
            radius = 8 if selected else 6
            painter.setPen(QPen(color, 2))
            painter.setBrush(
                QBrush(QColor(color.red(), color.green(), color.blue(), 35))
            )
            painter.drawEllipse(
                QPointF(px, py),
                radius + (5 if selected else 2),
                radius + (5 if selected else 2),
            )
            painter.setBrush(QBrush(color))
            painter.drawEllipse(QPointF(px, py), radius / 2, radius / 2)
            heading = math.radians(float(asset.get("heading", 0.0)) - 90)
            tip = QPointF(px + math.cos(heading) * 17, py + math.sin(heading) * 17)
            painter.drawLine(QPointF(px, py), tip)
            painter.setPen(QPen(QColor("#c9e8ef"), 1))
            painter.setFont(QFont("DejaVu Sans", 7, QFont.Weight.Bold))
            painter.drawText(int(px + 10), int(py - 8), str(asset.get("id", "ASSET")))

        painter.end()


class CommandControlCenterPage(QWidget):
    """Multi-asset command center. Demo telemetry can be replaced via set_snapshot()."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._selected_id = "UAV-01"
        self._demo_assets = [
            {
                "id": "UAV-01",
                "type": "MULTIROTOR",
                "status": "ACTIVE",
                "x": 185,
                "y": 260,
                "heading": 38,
                "battery": 87,
                "link": 96,
                "mission": "PERIMETER SURVEY",
            },
            {
                "id": "UAV-02",
                "type": "MULTIROTOR",
                "status": "NOMINAL",
                "x": 510,
                "y": 430,
                "heading": 126,
                "battery": 72,
                "link": 91,
                "mission": "AREA MAPPING",
            },
            {
                "id": "UGV-01",
                "type": "GROUND ROBOT",
                "status": "CAUTION",
                "x": 720,
                "y": 185,
                "heading": 218,
                "battery": 54,
                "link": 78,
                "mission": "INSPECTION ROUTE",
            },
            {
                "id": "ROBOT-ARM-01",
                "type": "INDUSTRIAL ARM",
                "status": "NOMINAL",
                "x": 340,
                "y": 570,
                "heading": 305,
                "battery": 99,
                "link": 99,
                "mission": "PICK & PLACE CELL",
            },
            {
                "id": "USV-01",
                "type": "SURFACE VESSEL",
                "status": "OFFLINE",
                "x": 860,
                "y": 490,
                "heading": 90,
                "battery": 61,
                "link": 0,
                "mission": "HARBOR PATROL",
            },
        ]
        self._snapshot = {
            "assets": [dict(item) for item in self._demo_assets],
            "alerts": [],
            "events": [],
        }
        self._build_ui()
        self._refresh(self._snapshot)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick_demo)
        self._timer.start(900)

    def _build_ui(self):
        self.setObjectName("CommandControlCenterPage")
        self.setStyleSheet("""
            QWidget#CommandControlCenterPage {background:#040b12;color:#d8edf3;}
            QLabel {background:transparent;}
            QFrame[panel="true"] {background:#081722;border:1px solid #173746;border-radius:5px;}
            QListWidget {background:#06131d;border:0;color:#b9d3dc;outline:0;font-size:10px;}
            QListWidget::item {padding:9px 7px;border-bottom:1px solid #142d39;}
            QListWidget::item:selected {background:#123342;color:#7cebdc;border-left:3px solid #59e6d0;}
            QPushButton {background:#102a37;border:1px solid #285364;color:#a9dce5;padding:7px 10px;font-size:8px;font-weight:900;letter-spacing:1px;}
            QPushButton:hover {background:#174354;border-color:#55d8e7;}
            QProgressBar {background:#10232e;border:0;height:5px;text-align:center;}
            QProgressBar::chunk {background:#54d9c2;}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 11, 14, 11)
        root.setSpacing(8)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("AEROS  /  COMMAND & CONTROL")
        title.setStyleSheet(
            "color:#e1f7fb;font-size:19px;font-weight:1000;letter-spacing:2.4px;"
        )
        sub = QLabel("MULTI-DOMAIN SITUATIONAL AWARENESS  /  ASSET COORDINATION")
        sub.setStyleSheet(
            "color:#638a9b;font-size:8px;font-weight:800;letter-spacing:1.2px;"
        )
        title_box.addWidget(title)
        title_box.addWidget(sub)
        header.addLayout(title_box)
        header.addStretch()
        self.demo_badge = QLabel("●  SIMULATED DATA  /  NO LIVE CONNECTION")
        self.demo_badge.setStyleSheet(
            "color:#ffc36a;font-size:9px;font-weight:1000;letter-spacing:1px;padding:7px;border:1px solid #76552d;"
        )
        header.addWidget(self.demo_badge)
        root.addLayout(header)

        metrics = QHBoxLayout()
        self.metric_labels = {}
        for key, label, value in (
            ("assets", "REGISTERED ASSETS", "05"),
            ("active", "ACTIVE MISSIONS", "03"),
            ("alerts", "OPEN ALERTS", "02"),
            ("links", "ONLINE LINKS", "04 / 05"),
            ("readiness", "OPERATIONAL READINESS", "80%"),
        ):
            card = self._panel()
            box = QVBoxLayout(card)
            box.setContentsMargins(10, 7, 10, 7)
            small = QLabel(label)
            small.setStyleSheet(
                "color:#63899a;font-size:7px;font-weight:900;letter-spacing:1px;"
            )
            val = QLabel(value)
            val.setStyleSheet("color:#d8f5f7;font-size:17px;font-weight:1000;")
            box.addWidget(small)
            box.addWidget(val)
            metrics.addWidget(card, 1)
            self.metric_labels[key] = val
        root.addLayout(metrics)

        body = QGridLayout()
        body.setHorizontalSpacing(8)
        body.setVerticalSpacing(8)
        root.addLayout(body, 1)

        asset_panel = self._panel()
        asset_box = QVBoxLayout(asset_panel)
        asset_box.setContentsMargins(9, 9, 9, 9)
        asset_box.addWidget(
            self._section_title("01  /  ASSET REGISTRY", "PLATFORM / STATE / TASK")
        )
        self.asset_list = QListWidget()
        self.asset_list.currentItemChanged.connect(self._on_asset_selected)
        asset_box.addWidget(self.asset_list, 1)
        self.asset_summary = QLabel("SELECT AN ASSET TO INSPECT")
        self.asset_summary.setStyleSheet("color:#63899a;font-size:8px;font-weight:800;")
        asset_box.addWidget(self.asset_summary)
        body.addWidget(asset_panel, 0, 0, 2, 1)

        map_panel = self._panel()
        map_box = QVBoxLayout(map_panel)
        map_box.setContentsMargins(9, 9, 9, 9)
        map_head = QHBoxLayout()
        map_head.addWidget(
            self._section_title(
                "02  /  OPERATIONAL PICTURE", "TACTICAL OVERVIEW / LOCAL GRID"
            )
        )
        map_head.addStretch()
        self.map_clock = QLabel("--:--:-- UTC")
        self.map_clock.setStyleSheet("color:#70c9d9;font-size:8px;font-weight:900;")
        map_head.addWidget(self.map_clock)
        map_box.addLayout(map_head)
        self.tactical_map = TacticalOverview()
        map_box.addWidget(self.tactical_map, 1)
        legend = QLabel(
            "● ACTIVE     ● NOMINAL     ● CAUTION     ● OFFLINE       /       POSITION DATA: SIMULATED"
        )
        legend.setStyleSheet(
            "color:#7296a4;font-size:7px;font-weight:800;letter-spacing:.7px;"
        )
        map_box.addWidget(legend)
        body.addWidget(map_panel, 0, 1, 2, 1)

        detail_panel = self._panel()
        detail_box = QVBoxLayout(detail_panel)
        detail_box.setContentsMargins(10, 9, 10, 9)
        detail_box.addWidget(
            self._section_title(
                "03  /  SELECTED ASSET", "STATUS / COMMUNICATION / TASK"
            )
        )
        self.detail_name = QLabel("UAV-01")
        self.detail_name.setStyleSheet("color:#e0faff;font-size:17px;font-weight:1000;")
        detail_box.addWidget(self.detail_name)
        self.detail_type = QLabel("MULTIROTOR  /  ACTIVE")
        self.detail_type.setStyleSheet("color:#65d9ce;font-size:8px;font-weight:900;")
        detail_box.addWidget(self.detail_type)
        self.detail_rows = {}
        for key, label in (
            ("mission", "ASSIGNED TASK"),
            ("position", "POSITION"),
            ("heading", "HEADING"),
            ("link", "DATA LINK"),
        ):
            row = QHBoxLayout()
            name = QLabel(label)
            name.setStyleSheet("color:#63899a;font-size:8px;font-weight:800;")
            value = QLabel("--")
            value.setAlignment(Qt.AlignmentFlag.AlignRight)
            value.setStyleSheet("color:#d5edf2;font-size:9px;font-weight:900;")
            row.addWidget(name)
            row.addStretch()
            row.addWidget(value)
            detail_box.addLayout(row)
            self.detail_rows[key] = value
        detail_box.addWidget(QLabel("ENERGY RESERVE"))
        self.battery_bar = QProgressBar()
        self.battery_bar.setRange(0, 100)
        self.battery_bar.setTextVisible(False)
        detail_box.addWidget(self.battery_bar)
        self.battery_text = QLabel("-- %")
        self.battery_text.setStyleSheet("color:#a9dce5;font-size:9px;font-weight:900;")
        detail_box.addWidget(self.battery_text)
        detail_box.addStretch()
        self.ack_button = QPushButton("ACKNOWLEDGE DEMO ALERT")
        self.ack_button.clicked.connect(self._acknowledge_demo_alert)
        detail_box.addWidget(self.ack_button)
        ack_note = QLabel("DEMO UI ACTION ONLY  /  NO HARDWARE COMMAND")
        ack_note.setStyleSheet("color:#a8875b;font-size:7px;font-weight:800;")
        detail_box.addWidget(ack_note)
        body.addWidget(detail_panel, 0, 2, 1, 1)

        alert_panel = self._panel()
        alert_box = QVBoxLayout(alert_panel)
        alert_box.setContentsMargins(10, 9, 10, 9)
        alert_box.addWidget(
            self._section_title("04  /  ALERTS & EVENTS", "SIMULATED EVENT STREAM")
        )
        self.event_log = QListWidget()
        self.event_log.setMaximumHeight(170)
        alert_box.addWidget(self.event_log, 1)
        body.addWidget(alert_panel, 1, 2, 1, 1)

        body.setColumnStretch(0, 2)
        body.setColumnStretch(1, 6)
        body.setColumnStretch(2, 2)

        footer = QHBoxLayout()
        footer.addWidget(QLabel("AEROS C2  /  DATA ADAPTER: NORMALIZED SNAPSHOT API"))
        footer.addStretch()
        footer.addWidget(QLabel("DEMO FEED IS NOT CONNECTED TO REAL VEHICLES"))
        for label in (footer.itemAt(0).widget(), footer.itemAt(2).widget()):
            label.setStyleSheet(
                "color:#4f7483;font-size:7px;font-weight:900;letter-spacing:.8px;"
            )
        root.addLayout(footer)

    def _panel(self):
        panel = QFrame()
        panel.setProperty("panel", True)
        return panel

    def _section_title(self, title, subtitle):
        label = QLabel(f"{title}   /   {subtitle}")
        label.setStyleSheet(
            "color:#70c8d8;font-size:8px;font-weight:1000;letter-spacing:.8px;padding-bottom:5px;"
        )
        return label

    def set_snapshot(self, snapshot):
        """Accept a normalized real or simulated snapshot from an external adapter.

        Expected shape:
          {"assets": [{"id", "type", "status", "x", "y", "heading",
                       "battery", "link", "mission"}],
           "alerts": [{"severity", "message", "timestamp"}],
           "events": [{"message", "timestamp"}]}
        """
        self._external_data = True
        if hasattr(self, "_timer"):
            self._timer.stop()
        self._snapshot = {
            "assets": [dict(item) for item in snapshot.get("assets", [])],
            "alerts": [dict(item) for item in snapshot.get("alerts", [])],
            "events": [dict(item) for item in snapshot.get("events", [])],
        }
        self.map_clock.setText(datetime.utcnow().strftime("%H:%M:%S UTC"))
        self._refresh(self._snapshot)

    def _refresh(self, snapshot):
        assets = snapshot.get("assets", [])
        counts = {
            state: sum(str(a.get("status", "")).upper() == state for a in assets)
            for state in ("ACTIVE", "NOMINAL", "CAUTION", "OFFLINE")
        }
        online = len(assets) - counts["OFFLINE"]
        self.metric_labels["assets"].setText(f"{len(assets):02d}")
        self.metric_labels["active"].setText(f"{counts['ACTIVE']:02d}")
        self.metric_labels["alerts"].setText(f"{len(snapshot.get('alerts', [])):02d}")
        self.metric_labels["links"].setText(f"{online:02d} / {len(assets):02d}")
        self.metric_labels["readiness"].setText(
            f"{(online * 100 // max(1, len(assets))):02d}%"
        )

        previous = self._selected_id
        self.asset_list.blockSignals(True)
        self.asset_list.clear()
        for asset in assets:
            item = QListWidgetItem(
                f"{asset.get('id', 'UNKNOWN')}   ·   {asset.get('type', 'ASSET')}\n{asset.get('status', 'UNKNOWN')}  /  {asset.get('mission', 'NO TASK')}"
            )
            item.setData(Qt.ItemDataRole.UserRole, asset.get("id"))
            self.asset_list.addItem(item)
            if asset.get("id") == previous:
                self.asset_list.setCurrentItem(item)
        if self.asset_list.currentItem() is None and self.asset_list.count():
            self.asset_list.setCurrentRow(0)
        self.asset_list.blockSignals(False)
        if self.asset_list.currentItem():
            self._selected_id = self.asset_list.currentItem().data(
                Qt.ItemDataRole.UserRole
            )
        self.tactical_map.set_state(assets, self._selected_id)

        lines = []
        for alert in snapshot.get("alerts", []):
            severity = str(alert.get("severity", "INFO")).upper()
            lines.append(f"[{severity}] {alert.get('message', 'Alert')}")
        for event in snapshot.get("events", []):
            lines.append(f"[EVENT] {event.get('message', '')}")
        if lines:
            self.event_log.clear()
            for line in lines[-30:]:
                self.event_log.addItem(line)
        self._update_details()

    def _on_asset_selected(self, current, previous):
        if current is None:
            return
        self._selected_id = current.data(Qt.ItemDataRole.UserRole)
        self.tactical_map.set_state(self._snapshot.get("assets", []), self._selected_id)
        self._update_details()

    def _update_details(self):
        asset = next(
            (
                a
                for a in self._snapshot.get("assets", [])
                if a.get("id") == self._selected_id
            ),
            None,
        )
        if not asset:
            self.detail_name.setText("NO ASSET SELECTED")
            return
        self.detail_name.setText(str(asset.get("id", "UNKNOWN")))
        self.detail_type.setText(
            f"{asset.get('type', 'ASSET')}  /  {asset.get('status', 'UNKNOWN')}"
        )
        self.detail_rows["mission"].setText(str(asset.get("mission", "UNASSIGNED")))
        self.detail_rows["position"].setText(
            f"X {float(asset.get('x', 0)):.1f}  /  Y {float(asset.get('y', 0)):.1f} M"
        )
        self.detail_rows["heading"].setText(
            f"{float(asset.get('heading', 0)) % 360:03.0f} DEG"
        )
        self.detail_rows["link"].setText(f"{float(asset.get('link', 0)):.0f}%")
        battery = max(0, min(100, int(float(asset.get("battery", 0)))))
        self.battery_bar.setValue(battery)
        self.battery_text.setText(f"{battery:02d} %")

    def _acknowledge_demo_alert(self):
        alerts = self._snapshot.get("alerts", [])
        if alerts:
            alerts.pop(0)
            self._refresh(self._snapshot)
        else:
            self.event_log.addItem("[DEMO] No unacknowledged alerts.")

    def _tick_demo(self):
        self._phase += 0.16
        assets = [dict(item) for item in self._demo_assets]
        for index, asset in enumerate(assets):
            if asset["status"] == "OFFLINE":
                continue
            asset["x"] += math.sin(self._phase * 0.7 + index) * 1.8
            asset["y"] += math.cos(self._phase * 0.55 + index * 0.4) * 1.4
            asset["heading"] = (
                asset["heading"] + math.sin(self._phase + index) * 0.8
            ) % 360
            asset["link"] = max(
                60, min(99, asset["link"] + math.sin(self._phase * 0.8 + index) * 0.7)
            )
        alerts = [
            {"severity": "CAUTION", "message": "UGV-01 proximity threshold exceeded"},
            {"severity": "LINK", "message": "USV-01 communication unavailable"},
        ]
        self._snapshot = {
            "assets": assets,
            "alerts": alerts,
            "events": [
                {"message": f"Telemetry frame {int(self._phase * 10):04d} received"}
            ],
        }
        self._refresh(self._snapshot)
        self.map_clock.setText(datetime.utcnow().strftime("%H:%M:%S UTC"))
