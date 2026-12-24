"""Teaching-grade quadrotor rigid-body model.

World frame: X-forward, Y-right, Z-up. Body frame: x=forward, y=right,
z=up. At the initial heading (yaw=0), World and Body axes coincide. Euler
angles are roll, pitch, yaw (radians), using ZYX rotation order.
This is a simplified educational model, not CFD or blade-element aerodynamics.
"""

from dataclasses import dataclass, field
import math


@dataclass
class QuadrotorParameters:
    mass: float = 1.2
    gravity: float = 9.80665
    arm_length: float = 0.17
    inertia: tuple = (0.018, 0.018, 0.032)
    thrust_coefficient: float = 1.9e-5
    torque_coefficient: float = 2.8e-7
    max_rotor_speed: float = 500.0
    motor_time_constant: float = 0.045
    linear_drag: float = 0.12
    angular_damping: float = 0.025


@dataclass
class QuadrotorState:
    position: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    velocity: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    euler: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    body_rates: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    motor_omega: list = field(default_factory=lambda: [0.0] * 4)
    motor_thrust: list = field(default_factory=lambda: [0.0] * 4)


class QuadrotorSimulator:
    """Quad-X model with motor lag, rigid-body dynamics, and attitude PD control."""

    def __init__(self, parameters=None):
        self.p = parameters or QuadrotorParameters()
        self.state = QuadrotorState()
        self.armed = False
        self.wind_velocity_enu = (0.0, 0.0, 0.0)
        self.command = {"throttle": 0.0, "roll": 0.0, "pitch": 0.0, "yaw_rate": 0.0}

    def set_wind_velocity(self, velocity_enu):
        """Set wind velocity in ENU; aerodynamic drag uses air-relative velocity."""
        values = tuple(float(v) for v in velocity_enu)
        if len(values) != 3 or not all(math.isfinite(v) for v in values):
            raise ValueError("wind velocity must contain three finite values")
        self.wind_velocity_enu = values

    def arm(self, enabled=True):
        self.armed = bool(enabled)
        if not self.armed:
            self.command = {"throttle": 0.0, "roll": 0.0, "pitch": 0.0, "yaw_rate": 0.0}
            self.state.motor_omega = [0.0] * 4
            self.state.motor_thrust = [0.0] * 4

    def set_command(self, throttle, roll=0.0, pitch=0.0, yaw_rate=0.0):
        values = tuple(float(v) for v in (throttle, roll, pitch, yaw_rate))
        if not all(math.isfinite(v) for v in values):
            raise ValueError("flight commands must be finite numbers")
        throttle, roll, pitch, yaw_rate = values
        self.command = {
            "throttle": max(0.0, min(1.0, throttle)) if self.armed else 0.0,
            "roll": max(-1.0, min(1.0, roll)),
            "pitch": max(-1.0, min(1.0, pitch)),
            "yaw_rate": max(-1.5, min(1.5, yaw_rate)),
        }

    @staticmethod
    def _rotation(roll, pitch, yaw):
        cr, sr = math.cos(roll), math.sin(roll)
        cp, sp = math.cos(pitch), math.sin(pitch)
        cy, sy = math.cos(yaw), math.sin(yaw)
        return (
            (cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr),
            (sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr),
            (-sp, cp * sr, cp * cr),
        )

    @staticmethod
    def _body_rates_to_euler_rates(roll, pitch, body_rates):
        """Convert body angular velocity (p, q, r) to ZYX Euler rates."""
        p, q, r = body_rates
        cos_pitch = math.cos(pitch)
        # Avoid an unbounded Euler-rate singularity near +/- 90 degree pitch.
        if abs(cos_pitch) < 1e-4:
            cos_pitch = math.copysign(1e-4, cos_pitch or 1.0)
        tan_pitch = math.sin(pitch) / cos_pitch
        sin_roll, cos_roll = math.sin(roll), math.cos(roll)
        return (
            p + sin_roll * tan_pitch * q + cos_roll * tan_pitch * r,
            cos_roll * q - sin_roll * r,
            sin_roll / cos_pitch * q + cos_roll / cos_pitch * r,
        )

    def _allocate_rotors(self, total_thrust, tau_x, tau_y, tau_z):
        """Return squared motor speeds from requested collective force and torques.

        The mixer is written in rotor thrust units. Yaw torque is converted to
        equivalent thrust using k_m/k_f; this avoids mixing incompatible units.
        Rotor order and signs match the torque reconstruction in step().
        """
        p = self.p
        arm = p.arm_length / math.sqrt(2.0)
        yaw_thrust_equivalent = p.torque_coefficient / p.thrust_coefficient
        if yaw_thrust_equivalent <= 0.0 or arm <= 0.0:
            raise ValueError("arm length and motor coefficients must be positive")
        rotor_thrust = (
            total_thrust / 4.0
            + tau_x / (4.0 * arm)
            - tau_y / (4.0 * arm)
            - tau_z / (4.0 * yaw_thrust_equivalent),
            total_thrust / 4.0
            + tau_x / (4.0 * arm)
            + tau_y / (4.0 * arm)
            + tau_z / (4.0 * yaw_thrust_equivalent),
            total_thrust / 4.0
            - tau_x / (4.0 * arm)
            + tau_y / (4.0 * arm)
            - tau_z / (4.0 * yaw_thrust_equivalent),
            total_thrust / 4.0
            - tau_x / (4.0 * arm)
            - tau_y / (4.0 * arm)
            + tau_z / (4.0 * yaw_thrust_equivalent),
        )
        return [
            max(0.0, min(p.max_rotor_speed**2, thrust / p.thrust_coefficient))
            for thrust in rotor_thrust
        ]

    def step(self, dt):
        """Advance the model by dt seconds; callers should use a fixed small step."""
        if not math.isfinite(dt) or dt <= 0.0 or dt > 0.05:
            raise ValueError("dt must be finite and in (0, 0.05] seconds")
        s, p = self.state, self.p
        roll, pitch, yaw = s.euler
        if self.armed:
            roll_sp = self.command["roll"] * math.radians(25.0)
            pitch_sp = self.command["pitch"] * math.radians(25.0)
            yaw_rate_sp = self.command["yaw_rate"]
            tau_x = 7.0 * (roll_sp - roll) - 1.8 * s.body_rates[0]
            tau_y = 7.0 * (pitch_sp - pitch) - 1.8 * s.body_rates[1]
            tau_z = 0.018 * (yaw_rate_sp - s.body_rates[2])
            total_thrust = (
                self.command["throttle"]
                * 4.0
                * p.thrust_coefficient
                * p.max_rotor_speed**2
            )
        else:
            tau_x = tau_y = tau_z = total_thrust = 0.0

        omega_sq = self._allocate_rotors(total_thrust, tau_x, tau_y, tau_z)
        tau_m = max(1e-4, p.motor_time_constant)
        for i in range(4):
            target = math.sqrt(omega_sq[i]) if self.armed else 0.0
            s.motor_omega[i] += (target - s.motor_omega[i]) * min(1.0, dt / tau_m)
            s.motor_thrust[i] = p.thrust_coefficient * s.motor_omega[i] ** 2

        arm = p.arm_length / math.sqrt(2.0)
        kf, km = p.thrust_coefficient, p.torque_coefficient
        thrust = sum(s.motor_thrust)
        tx = arm * (
            s.motor_thrust[0]
            + s.motor_thrust[1]
            - s.motor_thrust[2]
            - s.motor_thrust[3]
        )
        ty = arm * (
            -s.motor_thrust[0]
            + s.motor_thrust[1]
            + s.motor_thrust[2]
            - s.motor_thrust[3]
        )
        tz = (km / kf) * (
            -s.motor_thrust[0]
            + s.motor_thrust[1]
            - s.motor_thrust[2]
            + s.motor_thrust[3]
        )
        wx, wy, wz = s.body_rates
        ix, iy, iz = p.inertia
        angular_acc = [
            (tx - (iz - iy) * wy * wz - p.angular_damping * wx) / ix,
            (ty - (ix - iz) * wx * wz - p.angular_damping * wy) / iy,
            (tz - (iy - ix) * wx * wy - p.angular_damping * wz) / iz,
        ]
        for i in range(3):
            s.body_rates[i] += angular_acc[i] * dt
        euler_rates = self._body_rates_to_euler_rates(
            s.euler[0], s.euler[1], s.body_rates
        )
        for i in range(3):
            s.euler[i] += euler_rates[i] * dt

        rot = self._rotation(*s.euler)
        accel = [
            rot[0][2] * thrust / p.mass
            - p.linear_drag * (s.velocity[0] - self.wind_velocity_enu[0]) / p.mass,
            rot[1][2] * thrust / p.mass
            - p.linear_drag * (s.velocity[1] - self.wind_velocity_enu[1]) / p.mass,
            rot[2][2] * thrust / p.mass
            - p.gravity
            - p.linear_drag * (s.velocity[2] - self.wind_velocity_enu[2]) / p.mass,
        ]
        for i in range(3):
            s.velocity[i] += accel[i] * dt
            s.position[i] += s.velocity[i] * dt
        if s.position[2] < 0.0:
            s.position[2] = 0.0
            if s.velocity[2] < 0.0:
                s.velocity[2] = 0.0
            s.euler[0] *= 0.98
            s.euler[1] *= 0.98
            s.body_rates[0] *= 0.98
            s.body_rates[1] *= 0.98
        return s
