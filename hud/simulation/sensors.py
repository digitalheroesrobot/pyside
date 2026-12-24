"""Seedable IMU, barometer, GNSS and magnetometer models.

Outputs are synthetic measurements for education, not hardware drivers.
Bias random-walk parameters are in sensor-units / sqrt(second).
"""

from dataclasses import dataclass
import math
import random


@dataclass
class SensorNoise:
    gyro_std: float = 0.002
    accel_std: float = 0.03
    barometer_std: float = 0.15
    gps_position_std: float = 1.2
    gps_velocity_std: float = 0.08
    gyro_bias_walk_std: float = 0.00008
    accel_bias_walk_std: float = 0.002
    magnetometer_std: float = 0.004


class SensorSuite:
    """Generate noisy sensor samples with persistent bias and magnetic heading."""

    def __init__(
        self, noise=None, seed=7, gravity=9.80665, magnetic_field_enu=(0.22, 0.0, 0.43)
    ):
        self.noise = noise or SensorNoise()
        self.gravity = float(gravity)
        self.magnetic_field_enu = tuple(float(v) for v in magnetic_field_enu)
        if len(self.magnetic_field_enu) != 3 or not all(
            math.isfinite(v) for v in self.magnetic_field_enu
        ):
            raise ValueError("magnetic field must contain three finite ENU values")
        self._rng = random.Random(seed)
        self.gyro_bias = [0.0, 0.0, 0.0]
        self.accel_bias = [0.0, 0.0, 0.0]

    def _normal(self, mean, std):
        return self._rng.gauss(mean, max(0.0, std))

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
    def _transpose_multiply(rotation, vector):
        return tuple(
            sum(rotation[row][col] * vector[row] for row in range(3))
            for col in range(3)
        )

    def sample(self, state, acceleration_enu, dt=0.005):
        """Return sensor observations; dt advances the slowly varying bias."""
        if not math.isfinite(dt) or dt <= 0.0 or dt > 0.1:
            raise ValueError("dt must be finite and in (0, 0.1] seconds")
        if len(acceleration_enu) != 3 or not all(
            math.isfinite(float(v)) for v in acceleration_enu
        ):
            raise ValueError("acceleration must contain three finite values")
        acceleration_enu = tuple(float(v) for v in acceleration_enu)
        for axis in range(3):
            self.gyro_bias[axis] += self._normal(
                0.0, self.noise.gyro_bias_walk_std * math.sqrt(dt)
            )
            self.accel_bias[axis] += self._normal(
                0.0, self.noise.accel_bias_walk_std * math.sqrt(dt)
            )

        rotation = self._rotation(*state.euler)
        specific_force_enu = (
            acceleration_enu[0],
            acceleration_enu[1],
            acceleration_enu[2] + self.gravity,
        )
        specific_force_body = self._transpose_multiply(rotation, specific_force_enu)
        magnetic_body = self._transpose_multiply(rotation, self.magnetic_field_enu)
        gyro = tuple(
            state.body_rates[i]
            + self.gyro_bias[i]
            + self._normal(0.0, self.noise.gyro_std)
            for i in range(3)
        )
        accel = tuple(
            specific_force_body[i]
            + self.accel_bias[i]
            + self._normal(0.0, self.noise.accel_std)
            for i in range(3)
        )
        magnetometer = tuple(
            magnetic_body[i] + self._normal(0.0, self.noise.magnetometer_std)
            for i in range(3)
        )
        return {
            "imu": {"gyro_rad_s": gyro, "accel_m_s2": accel},
            "magnetometer": {"field_body": magnetometer},
            "barometer": {
                "altitude_m": state.position[2]
                + self._normal(0.0, self.noise.barometer_std)
            },
            "gnss": {
                "position_enu_m": tuple(
                    state.position[i] + self._normal(0.0, self.noise.gps_position_std)
                    for i in range(3)
                ),
                "velocity_enu_m_s": tuple(
                    state.velocity[i] + self._normal(0.0, self.noise.gps_velocity_std)
                    for i in range(3)
                ),
            },
        }
