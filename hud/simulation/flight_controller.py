"""Cascaded position/altitude controller for the educational quadrotor.

The outer loop requests bounded World XYZ accelerations (X-forward, Y-right,
Z-up). These are converted to small-angle roll/pitch references; the simulator's inner attitude PD loop then
tracks them. This is a classroom controller, not a certified flight stack.
"""

from dataclasses import dataclass
import math


@dataclass
class FlightControlOutput:
    throttle: float
    roll: float
    pitch: float
    yaw_rate: float
    reached_home: bool = False


class PositionHoldController:
    def __init__(self, simulator, max_tilt_deg=20.0):
        self.simulator = simulator
        self.max_tilt = math.radians(max_tilt_deg)
        self.position_target = [0.0, 0.0]
        self.altitude_target = 0.0
        self.yaw_target = 0.0
        self.home = [0.0, 0.0]
        self.mode = "IDLE"
        self.kp_xy = 0.9
        self.kd_xy = 1.35
        self.kp_z = 2.0
        self.kd_z = 1.4
        self.max_horizontal_accel = 2.5
        self.max_vertical_accel = 3.0
        self.home_radius = 0.20

    def capture_home(self, state):
        self.home = [float(state.position[0]), float(state.position[1])]
        self.position_target = self.home[:]
        self.yaw_target = float(state.euler[2])

    def hold_current(self, state):
        self.position_target = [float(state.position[0]), float(state.position[1])]
        self.altitude_target = max(0.0, float(state.position[2]))
        self.yaw_target = float(state.euler[2])
        self.mode = "HOLD"

    def takeoff(self, state, altitude=2.0):
        self.hold_current(state)
        self.altitude_target = max(0.5, float(altitude))
        self.mode = "TAKEOFF"

    def land(self, state):
        self.position_target = [float(state.position[0]), float(state.position[1])]
        self.altitude_target = 0.0
        self.yaw_target = float(state.euler[2])
        self.mode = "LAND"

    def return_home(self, state, altitude=2.0):
        self.position_target = self.home[:]
        self.altitude_target = max(float(altitude), float(state.position[2]))
        self.yaw_target = float(state.euler[2])
        self.mode = "RTL"

    @staticmethod
    def _clamp(value, low, high):
        return max(low, min(high, value))

    def update(self, state, dt):
        if not math.isfinite(dt) or dt <= 0.0 or dt > 0.1:
            raise ValueError("dt must be finite and in (0, 0.1] seconds")
        if self.mode in ("IDLE", "MANUAL"):
            return FlightControlOutput(0.0, 0.0, 0.0, 0.0)

        ex = self.position_target[0] - state.position[0]
        ey = self.position_target[1] - state.position[1]
        ax = self._clamp(
            self.kp_xy * ex - self.kd_xy * state.velocity[0],
            -self.max_horizontal_accel,
            self.max_horizontal_accel,
        )
        ay = self._clamp(
            self.kp_xy * ey - self.kd_xy * state.velocity[1],
            -self.max_horizontal_accel,
            self.max_horizontal_accel,
        )
        yaw = state.euler[2]
        # Rotate ENU acceleration into the current heading-aligned body frame.
        body_x = math.cos(yaw) * ax + math.sin(yaw) * ay
        body_y = -math.sin(yaw) * ax + math.cos(yaw) * ay
        pitch_ref = math.atan2(body_x, self.simulator.p.gravity)
        # Positive roll tilts thrust toward -Y in this +Y-right, +Z-up frame.
        roll_ref = -math.atan2(body_y, self.simulator.p.gravity)
        roll_ref = self._clamp(roll_ref, -self.max_tilt, self.max_tilt)
        pitch_ref = self._clamp(pitch_ref, -self.max_tilt, self.max_tilt)

        ez = self.altitude_target - state.position[2]
        az = self._clamp(
            self.kp_z * ez - self.kd_z * state.velocity[2],
            -self.max_vertical_accel,
            self.max_vertical_accel,
        )
        p = self.simulator.p
        hover_throttle = (
            p.mass * p.gravity / (4.0 * p.thrust_coefficient * p.max_rotor_speed**2)
        )
        attitude_compensation = max(0.65, math.cos(roll_ref) * math.cos(pitch_ref))
        throttle = (
            hover_throttle * (p.gravity + az) / p.gravity
        ) / attitude_compensation
        throttle = self._clamp(throttle, 0.0, 1.0)

        yaw_error = (self.yaw_target - yaw + math.pi) % (2.0 * math.pi) - math.pi
        yaw_rate = self._clamp(1.5 * yaw_error, -0.8, 0.8)
        reached_home = (
            self.mode == "RTL"
            and math.hypot(ex, ey) <= self.home_radius
            and abs(state.velocity[0]) < 0.25
            and abs(state.velocity[1]) < 0.25
        )
        if reached_home:
            self.land(state)
        return FlightControlOutput(
            throttle,
            self._clamp(roll_ref / math.radians(25.0), -1.0, 1.0),
            self._clamp(pitch_ref / math.radians(25.0), -1.0, 1.0),
            yaw_rate,
            reached_home,
        )
