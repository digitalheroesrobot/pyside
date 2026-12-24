"""Testable end-to-end waypoint mission simulation for the Mission HUD."""

import math

from hud.simulation.environment import BatteryModel
from hud.simulation.flight_controller import PositionHoldController
from hud.simulation.mission import MissionExecutor
from hud.simulation.mission_planner import plan_demo_mission
from hud.simulation.quadrotor import QuadrotorSimulator


class MissionFlightSimulation:
    """Connect mission guards, position control, quadrotor physics and battery."""

    def __init__(self, waypoints=None, home=(0.0, 0.0, 0.0)):
        self._waypoints = (
            [tuple(point) for point in waypoints]
            if waypoints is not None
            else plan_demo_mission()[1]
        )
        self.home = tuple(float(v) for v in home)
        self._reset_models()
        self.phase = "IDLE"

    def _reset_models(self):
        self.simulator = QuadrotorSimulator()
        self.controller = PositionHoldController(self.simulator)
        self.battery = BatteryModel(capacity_ah=5.0, initial_soc=0.86)
        self.mission = MissionExecutor(
            self._waypoints,
            home=self.home,
            acceptance_radius=0.3,
            max_arrival_speed=0.3,
            geofence_radius=15.0,
            min_altitude=0.0,
            max_altitude=15.0,
            low_battery_threshold=0.2,
        )

    def start(self):
        if self.phase not in ("IDLE", "COMPLETE", "ABORTED"):
            raise RuntimeError("mission is already running")
        self._reset_models()
        self.simulator.arm(True)
        self.controller.capture_home(self.simulator.state)
        self.controller.takeoff(self.simulator.state, altitude=2.0)
        self.phase = "TAKEOFF"

    def pause(self):
        if self.phase != "ACTIVE":
            raise RuntimeError("only an active mission can be paused")
        self.mission.pause()
        self.controller.hold_current(self.simulator.state)
        self.phase = "PAUSED"

    def resume(self):
        if self.phase != "PAUSED":
            raise RuntimeError("only a paused mission can be resumed")
        self.mission.resume()
        self.phase = "ACTIVE"

    def return_home(self):
        if not self.simulator.armed or self.phase in ("COMPLETE", "ABORTED"):
            return
        self.mission.request_return_home("Operator requested return home")
        self.controller.return_home(self.simulator.state, altitude=0.0)
        self.phase = "RETURN_HOME"

    def abort(self):
        if self.phase in ("COMPLETE", "ABORTED"):
            return
        self.mission.abort("Operator abort")
        if self.simulator.armed:
            self.controller.land(self.simulator.state)
            self.phase = "ABORT_LANDING"
        else:
            self.phase = "ABORTED"

    def step(self, dt=0.05, gnss_ok=True, link_ok=True):
        if not math.isfinite(dt) or dt <= 0 or dt > 0.1:
            raise ValueError("dt must be finite and in (0, 0.1]")
        if self.phase in ("IDLE", "COMPLETE", "ABORTED"):
            return self.snapshot()
        state = self.simulator.state
        output = None
        if self.phase == "TAKEOFF":
            output = self.controller.update(state, dt)
            if state.position[2] >= 1.9:
                self.mission.start()
                self.phase = "ACTIVE"
        if self.phase in ("ACTIVE", "RETURN_HOME"):
            status = self.mission.update(
                state.position,
                state.velocity,
                battery_fraction=self.battery.state_of_charge,
                link_ok=link_ok,
                gnss_ok=gnss_ok,
            )
            if status.state == "ACTIVE":
                self.controller.position_target = list(status.target[:2])
                self.controller.altitude_target = status.target[2]
                self.controller.mode = "HOLD"
                self.phase = "ACTIVE"
            elif status.state == "HOLD":
                self.controller.hold_current(state)
                self.phase = "PAUSED"
            elif status.state == "RETURN_HOME":
                self.controller.return_home(state, altitude=0.0)
                self.phase = "RETURN_HOME"
            elif status.state == "LANDING":
                self.controller.land(state)
                self.phase = "LANDING"
            output = self.controller.update(state, dt)
        elif self.phase in ("LANDING", "ABORT_LANDING"):
            output = self.controller.update(state, dt)
            if state.position[2] <= 0.05 and abs(state.velocity[2]) <= 0.12:
                if self.phase == "LANDING":
                    self.mission.confirm_landed(state.position[2], state.velocity[2])
                    self.phase = "COMPLETE"
                else:
                    self.phase = "ABORTED"
                self.simulator.arm(False)
        elif self.phase == "PAUSED":
            output = self.controller.update(state, dt)

        if output is not None and self.simulator.armed:
            self.simulator.set_command(
                output.throttle, output.roll, output.pitch, output.yaw_rate
            )
        substeps = max(1, math.ceil(dt / 0.005))
        sub_dt = dt / substeps
        for _ in range(substeps):
            state = self.simulator.step(sub_dt)
            motor_load = sum(
                (omega / self.simulator.p.max_rotor_speed) ** 3
                for omega in state.motor_omega
            )
            self.battery.update(0.35 + 5.0 * motor_load, sub_dt)
        return self.snapshot()

    def snapshot(self):
        state = self.simulator.state
        return {
            "phase": self.phase,
            "mission_state": self.mission.state,
            "waypoint_index": self.mission.index,
            "position_enu_m": tuple(state.position),
            "velocity_enu_m_s": tuple(state.velocity),
            "battery_fraction": self.battery.state_of_charge,
            "message": self.mission.message,
            "armed": self.simulator.armed,
        }
