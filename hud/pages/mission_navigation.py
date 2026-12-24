"""Mission and navigation page. Embed MissionNavigationPage directly in any PySide6 application."""
import math
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QBrush
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget, QListWidget, QListWidgetItem
from hud.components import HudButton, StatusPill, TelemetryCard


class MissionMap(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent); self.setMinimumSize(520, 420); self.phase = 0
    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect(); p.fillRect(r, QColor("#07131e"))
        p.setPen(QPen(QColor("#173746"), 1))
        for x in range(0, r.width(), 32): p.drawLine(x, 0, x, r.height())
        for y in range(0, r.height(), 32): p.drawLine(0, y, r.width(), y)
        # Stylized terrain contours and a navigational route.
        p.setPen(QPen(QColor("#123c49"), 1.2))
        for k in range(7):
            path = []
            for x in range(0, r.width()+8, 8):
                y = int(r.height()*(.18+k*.105) + 22*math.sin(x/75+k*.8) + 9*math.cos(x/33+k))
                path.append((x, y))
            for a, b in zip(path, path[1:]): p.drawLine(*a, *b)
        pts = [(r.width()*.12,r.height()*.78),(r.width()*.27,r.height()*.62),(r.width()*.43,r.height()*.68),(r.width()*.60,r.height()*.38),(r.width()*.78,r.height()*.30),(r.width()*.88,r.height()*.16)]
        p.setPen(QPen(QColor("#43d9ce"), 2.5, Qt.PenStyle.DashLine))
        for a,b in zip(pts,pts[1:]): p.drawLine(int(a[0]),int(a[1]),int(b[0]),int(b[1]))
        p.setPen(Qt.PenStyle.NoPen)
        for i,(x,y) in enumerate(pts):
            p.setBrush(QBrush(QColor("#f2c76c" if i in (0,len(pts)-1) else "#4ce0d3")))
            p.drawEllipse(int(x)-5,int(y)-5,10,10)
        x,y=pts[3]; p.setBrush(QBrush(QColor(70,224,211,35))); p.drawEllipse(int(x)-24,int(y)-24,48,48)
        p.setPen(QPen(QColor("#eaf7f8"),1)); p.drawText(18,24,"MISSION AREA  /  LIVE TRACK PREVIEW")
        p.end()


class MissionNavigationPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent); self._build_ui()
    def _panel(self, title):
        f=QFrame(); f.setObjectName("Panel"); b=QVBoxLayout(f); b.setContentsMargins(14,12,14,12); b.setSpacing(10)
        l=QLabel(title.upper()); l.setObjectName("PanelTitle"); b.addWidget(l); return f,b
    def _build_ui(self):
        outer=QVBoxLayout(self); outer.setContentsMargins(18,14,18,14); outer.setSpacing(12)
        head=QHBoxLayout(); title=QLabel("AEROS  /  MISSION & NAVIGATION"); title.setStyleSheet("font-size:20px;font-weight:800;letter-spacing:3px;color:#e7f3f7")
        head.addWidget(title); head.addStretch(); head.addWidget(StatusPill("MISSION ACTIVE","online")); head.addWidget(StatusPill("GPS 3D FIX","online")); outer.addLayout(head)
        row=QHBoxLayout(); row.setSpacing(12); outer.addLayout(row,1)
        left=QVBoxLayout(); row.addLayout(left,1)
        map_panel,map_box=self._panel("Tactical navigation map"); self.map=MissionMap(); map_box.addWidget(self.map,1); left.addWidget(map_panel,1)
        metrics=QHBoxLayout()
        for c in (TelemetryCard("Route distance","2.85","km"),TelemetryCard("Home distance","0.72","km"),TelemetryCard("ETA","00:18","min"),TelemetryCard("Waypoints","06","")): metrics.addWidget(c)
        left.addLayout(metrics)
        right=QVBoxLayout(); row.addLayout(right)
        mission,mb=self._panel("Mission plan"); mission.setMinimumWidth(290)
        self.list=QListWidget()
        for i,name in enumerate(("TAKEOFF / HOME","WP-01  NORTH RIDGE","WP-02  SURVEY LINE A","WP-03  SURVEY LINE B","WP-04  RETURN CORRIDOR","LAND / HOME")):
            item=QListWidgetItem(f"{i+1:02d}   {name}"); self.list.addItem(item)
        self.list.setCurrentRow(2); mb.addWidget(self.list,1)
        actions=QHBoxLayout(); actions.addWidget(HudButton("EDIT ROUTE")); actions.addWidget(HudButton("SAVE PLAN","primary")); mb.addLayout(actions); right.addWidget(mission,1)
        status,sb=self._panel("Mission status")
        for line in ("ACTIVE LEG                 WP-02 → WP-03","CROSS TRACK ERROR             1.8 m","ALTITUDE TARGET              80 m","FLIGHT PROFILE             SURVEY"):
            sb.addWidget(QLabel(line))
        right.addWidget(status)
        alert=QLabel("ROUTE DISPLAY IS A SIMULATED HUD LAYER — NO FLIGHT PLAN IS SENT"); alert.setObjectName("Muted"); outer.addWidget(alert)
