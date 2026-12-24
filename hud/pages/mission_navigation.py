"""Mission and navigation page. Embed MissionNavigationPage directly in any PySide6 application."""
import math
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QBrush
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget, QListWidget, QListWidgetItem
from hud.components import HudButton, StatusPill, TelemetryCard
from hud.widgets.panels import HudPanel
from hud.simulation.quadrotor import QuadrotorSimulator
from hud.simulation.flight_controller import PositionHoldController
from hud.simulation.mission import MissionExecutor
from hud.simulation.mission_planner import plan_demo_mission
from hud.simulation.environment import BatteryModel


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
        super().__init__(parent)
        self.simulator = QuadrotorSimulator()
        self.flight_controller = PositionHoldController(self.simulator)
        self.battery_model = BatteryModel(capacity_ah=5.0, initial_soc=0.86)
        self.mission_executor = self._new_mission_executor()
        self._mission_phase = "IDLE"
        self._build_ui()
        self.mission_timer = QTimer(self)
        self.mission_timer.timeout.connect(self._mission_tick)
        self.mission_timer.start(50)

    @staticmethod
    def _new_mission_executor():
        _, waypoints = plan_demo_mission()
        return MissionExecutor(
            waypoints, home=(0.0, 0.0, 0.0), acceptance_radius=0.3,
            max_arrival_speed=0.3, geofence_radius=15.0,
            min_altitude=0.0, max_altitude=15.0,
            low_battery_threshold=0.2)

    def _start_mission(self):
        if self._mission_phase not in ("IDLE", "COMPLETE", "ABORTED"):
            return
        self.simulator.arm(True)
        self.mission_executor = self._new_mission_executor()
        self.list.clear()
        self.list.addItem("01   TAKEOFF / HOME")
        for index, point in enumerate(self.mission_executor.waypoints, 1):
            self.list.addItem(
                f"{index+1:02d}   A* WAYPOINT  {point[0]:.1f}, {point[1]:.1f}, {point[2]:.1f} m")
        self.list.addItem(f"{self.list.count()+1:02d}   LAND / HOME")
        self.flight_controller.capture_home(self.simulator.state)
        self.flight_controller.takeoff(self.simulator.state, altitude=2.0)
        self._mission_phase = "TAKEOFF"
        self.mission_pill.setText("MISSION / TAKEOFF")
        self.mission_detail.setText("Automatic takeoff to 2.0 m")

    def _pause_mission(self):
        if self.mission_executor.state != "ACTIVE":
            return
        self.mission_executor.pause()
        self.flight_controller.hold_current(self.simulator.state)
        self._mission_phase = "PAUSED"
        self.mission_pill.setText("MISSION / PAUSED")
        self.mission_detail.setText("Mission paused; position hold active")

    def _resume_mission(self):
        if self.mission_executor.state not in ("PAUSED", "HOLD"):
            return
        self.mission_executor.resume()
        self._mission_phase = "ACTIVE"
        self.mission_pill.setText("MISSION / ACTIVE")
        self.mission_detail.setText("Mission resumed by operator")

    def _return_home(self):
        if (not self.simulator.armed or
                self.mission_executor.state in ("COMPLETE", "ABORTED")):
            return
        self.mission_executor.request_return_home("Operator requested return home")
        self.flight_controller.return_home(self.simulator.state, altitude=0.0)
        self._mission_phase = "RETURN_HOME"
        self.mission_pill.setText("MISSION / RETURN HOME")
        self.mission_detail.setText("Returning to home before landing")

    def _abort_mission(self):
        if self.mission_executor.state in ("COMPLETE", "ABORTED"):
            return
        self.mission_executor.abort("Operator abort")
        if self.simulator.armed:
            self.flight_controller.land(self.simulator.state)
            self._mission_phase = "ABORT_LANDING"
            self.mission_pill.setText("MISSION / ABORT LANDING")
            self.mission_detail.setText("Mission aborted; performing controlled simulated landing")
        else:
            self._mission_phase = "ABORTED"
            self.mission_pill.setText("MISSION / ABORTED")
            self.mission_detail.setText("Mission aborted; vehicle already disarmed")

    def _mission_tick(self):
        if self._mission_phase in ("IDLE", "COMPLETE", "ABORTED"):
            return
        state = self.simulator.state
        output = None
        if self._mission_phase == "PAUSED":
            output = self.flight_controller.update(state, 0.05)
            self.simulator.set_command(output.throttle, output.roll,
                                       output.pitch, output.yaw_rate)
            for _ in range(10):
                state = self.simulator.step(0.005)
                motor_load = sum((omega / self.simulator.p.max_rotor_speed) ** 3
                                 for omega in state.motor_omega)
                self.battery_model.update(0.35 + 5.0 * motor_load, 0.005)
            self.position_detail.setText(
                f"{state.position[0]:.2f}, {state.position[1]:.2f}, {state.position[2]:.2f} m")
            return
        if self._mission_phase == "TAKEOFF":
            output = self.flight_controller.update(state, 0.05)
            if state.position[2] >= 1.9:
                self.mission_executor.start()
                self._mission_phase = "ACTIVE"
                self.mission_pill.setText("MISSION / ACTIVE")
                self.mission_detail.setText("Following guarded waypoint sequence")
        if self._mission_phase in ("ACTIVE", "RETURN_HOME"):
            status = self.mission_executor.update(
                state.position, state.velocity,
                battery_fraction=self.battery_model.state_of_charge)
            if status.state == "ACTIVE":
                self.flight_controller.position_target = list(status.target[:2])
                self.flight_controller.altitude_target = status.target[2]
                self.flight_controller.mode = "HOLD"
                self._mission_phase = "ACTIVE"
            elif status.state == "RETURN_HOME":
                self.flight_controller.return_home(state, altitude=0.0)
                self._mission_phase = "RETURN_HOME"
                self.mission_pill.setText("MISSION / RETURN HOME")
            elif status.state == "LANDING":
                self.flight_controller.land(state)
                self._mission_phase = "LANDING"
                self.mission_pill.setText("MISSION / LANDING")
            output = self.flight_controller.update(state, 0.05)
        elif self._mission_phase in ("LANDING", "ABORT_LANDING"):
            output = self.flight_controller.update(state, 0.05)
            if state.position[2] <= 0.05 and abs(state.velocity[2]) <= 0.12:
                if self._mission_phase == "LANDING":
                    self.mission_executor.confirm_landed(
                        state.position[2], state.velocity[2])
                    self._mission_phase = "COMPLETE"
                    self.mission_pill.setText("MISSION / COMPLETE")
                    self.mission_detail.setText("All waypoints completed and landed")
                else:
                    self._mission_phase = "ABORTED"
                    self.mission_pill.setText("MISSION / ABORTED")
                    self.mission_detail.setText("Controlled abort landing complete")
                self.simulator.arm(False)
        if output is not None and self.simulator.armed:
            self.simulator.set_command(output.throttle, output.roll,
                                       output.pitch, output.yaw_rate)
        for _ in range(10):
            state = self.simulator.step(0.005)
            motor_load = sum((omega / self.simulator.p.max_rotor_speed) ** 3
                             for omega in state.motor_omega)
            self.battery_model.update(0.35 + 5.0 * motor_load, 0.005)
        self.mission_detail.setText(
            f"{self.mission_executor.message}  |  ALT {state.position[2]:.2f} m")
        self.position_detail.setText(
            f"{state.position[0]:.2f}, {state.position[1]:.2f}, {state.position[2]:.2f} m")
        self.list.setCurrentRow(min(self.mission_executor.waypoint_index + 1,
                                    self.list.count() - 1))
    def _panel(self, title):
        panel = HudPanel(title, parent=self)
        return panel, panel.content_layout

    def _build_ui(self):
        outer=QVBoxLayout(self); outer.setContentsMargins(18,14,18,14); outer.setSpacing(12)
        head=QHBoxLayout(); title=QLabel("AEROS  /  MISSION & NAVIGATION"); title.setStyleSheet("font-size:20px;font-weight:800;letter-spacing:3px;color:#e7f3f7")
        head.addWidget(title); head.addStretch(); self.mission_pill=StatusPill("MISSION / IDLE","offline"); head.addWidget(self.mission_pill); head.addWidget(StatusPill("GPS 3D FIX","online")); outer.addLayout(head)
        row=QHBoxLayout(); row.setSpacing(12); outer.addLayout(row,1)
        left=QVBoxLayout(); row.addLayout(left,1)
        map_panel,map_box=self._panel("Tactical navigation map"); self.map=MissionMap(); map_box.addWidget(self.map,1); left.addWidget(map_panel,1)
        metrics=QHBoxLayout()
        for c in (TelemetryCard("Route distance","2.85","km"),TelemetryCard("Home distance","0.72","km"),TelemetryCard("ETA","00:18","min"),TelemetryCard("Waypoints","06","")): metrics.addWidget(c)
        left.addLayout(metrics)
        right=QVBoxLayout(); row.addLayout(right)
        mission,mb=self._panel("Mission plan"); mission.setMinimumWidth(290)
        self.list=QListWidget()
        self.list.addItem("01   TAKEOFF / HOME")
        for index, point in enumerate(self.mission_executor.waypoints, 1):
            self.list.addItem(
                f"{index+1:02d}   A* WAYPOINT  {point[0]:.1f}, {point[1]:.1f}, {point[2]:.1f} m")
        self.list.addItem(f"{self.list.count()+1:02d}   LAND / HOME")
        self.list.setCurrentRow(2); mb.addWidget(self.list,1)
        actions=QHBoxLayout()
        self.start_button=HudButton("START MISSION","primary")
        self.pause_button=HudButton("PAUSE")
        self.resume_button=HudButton("RESUME")
        self.start_button.clicked.connect(self._start_mission)
        self.pause_button.clicked.connect(self._pause_mission)
        self.resume_button.clicked.connect(self._resume_mission)
        actions.addWidget(self.start_button); actions.addWidget(self.pause_button)
        actions.addWidget(self.resume_button); mb.addLayout(actions)
        safety_actions=QHBoxLayout()
        self.rtl_button=HudButton("RETURN HOME")
        self.abort_button=HudButton("ABORT")
        self.rtl_button.clicked.connect(self._return_home)
        self.abort_button.clicked.connect(self._abort_mission)
        safety_actions.addWidget(self.rtl_button); safety_actions.addWidget(self.abort_button)
        mb.addLayout(safety_actions); right.addWidget(mission,1)
        status,sb=self._panel("Mission status")
        self.mission_detail=QLabel("Mission idle — start to begin simulated flight")
        self.mission_detail.setWordWrap(True)
        self.mission_detail.setStyleSheet("color:#9db8c5;font-size:11px;")
        sb.addWidget(self.mission_detail)
        sb.addWidget(QLabel("POSITION / ENU"))
        self.position_detail=QLabel("0.00, 0.00, 0.00 m")
        sb.addWidget(self.position_detail)
        right.addWidget(status)
        alert=QLabel("ROUTE DISPLAY IS A SIMULATED HUD LAYER — NO FLIGHT PLAN IS SENT"); alert.setObjectName("Muted"); outer.addWidget(alert)
