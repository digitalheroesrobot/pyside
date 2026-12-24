"""Teaching-grade quadrotor rigid-body model.

World frame: ENU (x=east, y=north, z=up). Body frame: x=forward,
y=right, z=down. Euler angles are roll, pitch, yaw (radians).
This is a simplified rigid-body model, not CFD or blade-element aerodynamics.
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
    max_rotor_speed: float = 950.0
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
    """Quad-X simulator with first-order motors and PD attitude control."""

    def __init__(self, parameters=None):
        self.p = parameters or QuadrotorParameters()
        self.state = QuadrotorState()
        self.armed = False
        self.command = {"throttle": 0.0, "roll": 0.0, "pitch": 0.0, "yaw_rate": 0.0}
        self._yaw_target = 0.0

    def arm(self, enabled=True):
        self.armed = bool(enabled)
        if not self.armed:
            self.command = {"throttle": 0.0, "roll": 0.0, "pitch": 0.0, "yaw_rate": 0.0}
            self.state.motor_omega = [0.0] * 4

    def set_command(self, throttle, roll=0.0, pitch=0.0, yaw_rate=0.0):
        self.command = {
            "throttle": max(0.0, min(1.0, float(throttle))) if self.armed else 0.0,
            "roll": max(-1.0, min(1.0, float(roll))),
            "pitch": max(-1.0, min(1.0, float(pitch))),
            "yaw_rate": max(-1.5, min(1.5, float(yaw_rate))),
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

    def step(self, dt):
        """Advance the physical model by dt seconds; use a fixed small timestep."""
        if dt <= 0.0 or dt > 0.05:
            raise ValueError("dt must be in (0, 0.05] seconds")
        s, p = self.state, self.p
        roll, pitch, yaw = s.euler
        if self.armed:
            # Pilot sticks request bounded attitude; yaw stick requests body yaw rate.
            roll_sp = self.command["roll"] * math.radians(25.0)
            pitch_sp = self.command["pitch"] * math.radians(25.0)
            yaw_rate_sp = self.command["yaw_rate"]
            kp, kd = (7.0, 1.8), (7.0, 1.8)
            tau_x = kp[0] * (roll_sp - roll) - kd[1] * s.body_rates[0]
            tau_y = kp[1] * (pitch_sp - pitch) - kd[1] * s.body_rates[1]
            tau_z = 0.018 * (yaw_rate_sp - s.body_rates[2])
            # Collective command is normalized to maximum total rotor thrust.
            total_thrust = self.command["throttle"] * 4.0 * p.thrust_coefficient * p.max_rotor_speed**2
        else:
            tau_x = tau_y = tau_z = total_thrust = 0.0

        # Quad-X allocation: alternating rotor spin directions; arm at 45 degrees.
        arm = p.arm_length / math.sqrt(2.0)
        kf, km = p.thrust_coefficient, p.torque_coefficient
        mix = (
            (0.25, -1/(4*arm),  1/(4*arm), -1/(4*km)),
            (0.25, -1/(4*arm), -1/(4*arm),  1/(4*km)),
            (0.25,  1/(4*arm), -1/(4*arm), -1/(4*km)),
            (0.25,  1/(4*arm),  1/(4*arm),  1/(4*km)),
        )
        # Solve in squared rotor speed; signs encode the X-frame rotor layout.
        desired = [total_thrust, tau_x, tau_y, tau_z]
        omega_sq = [max(0.0, min(p.max_rotor_speed**2,
                       sum(mix[i][j] * desired[j] for j in range(4)) / kf))
                    for i in range(4)]
        tau_m = max(1e-4, p.motor_time_constant)
        for i in range(4):
            target = math.sqrt(omega_sq[i]) if self.armed else 0.0
            s.motor_omega[i] += (target - s.motor_omega[i]) * min(1.0, dt/tau_m)
            s.motor_thrust[i] = kf * s.motor_omega[i]**2

        # Reconstruct forces/torques from actual motor outputs (not requested values).
        thrust = sum(s.motor_thrust)
        tx = arm * (s.motor_thrust[0] + s.motor_thrust[1] - s.motor_thrust[2] - s.motor_thrust[3])
        ty = arm * (-s.motor_thrust[0] + s.motor_thrust[1] + s.motor_thrust[2] - s.motor_thrust[3])
        tz = km * (-s.motor_thrust[0] + s.motor_thrust[1] - s.motor_thrust[2] + s.motor_thrust[3])
        wx, wy, wz = s.body_rates
        ix, iy, iz = p.inertia
        angular_acc = [
            (tx - (iz-iy)*wy*wz - p.angular_damping*wx) / ix,
            (ty - (ix-iz)*wx*wz - p.angular_damping*wy) / iy,
            (tz - (iy-ix)*wx*wy - p.angular_damping*wz) / iz,
        ]
        for i in range(3):
            s.body_rates[i] += angular_acc[i] * dt
            s.euler[i] += s.body_rates[i] * dt

        # Body +Z points down; thrust acts along body -Z. Convert to ENU.
        rot = self._rotation(*s.euler)
        accel = [
            rot[0][2] * -thrust / p.mass - p.linear_drag*s.velocity[0]/p.mass,
            rot[1][2] * -thrust / p.mass - p.linear_drag*s.velocity[1]/p.mass,
            p.gravity - rot[2][2] * thrust / p.mass - p.linear_drag*s.velocity[2]/p.mass,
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
        return s
