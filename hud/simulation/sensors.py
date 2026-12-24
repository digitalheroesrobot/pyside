"""Deterministic, seedable sensor models for quadrotor teaching experiments.

Sensor outputs are simulated measurements, not hardware drivers. Noise and bias
parameters use SI units. The module intentionally has no NumPy dependency.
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


class SensorSuite:
    """Generate noisy IMU, barometer, and GNSS observations from simulator truth."""

    def __init__(self, noise=None, seed=7, gravity=9.80665):
        self.noise = noise or SensorNoise()
        self.gravity = float(gravity)
        self._rng = random.Random(seed)
        self.gyro_bias = [0.0, 0.0, 0.0]
        self.accel_bias = [0.0, 0.0, 0.0]

    def _normal(self, mean, std):
        return self._rng.gauss(mean, max(0.0, std))

    def sample(self, state, acceleration_enu):
        """Return IMU, barometer and GNSS samples from truth state.

        acceleration_enu is the inertial acceleration in the ENU world frame.
        Accelerometer output is specific force expressed in body coordinates.
        """
        roll, pitch, yaw = state.euler
        cr, sr = math.cos(roll), math.sin(roll)
        cp, sp = math.cos(pitch), math.sin(pitch)
        cy, sy = math.cos(yaw), math.sin(yaw)
        # R maps body vectors to ENU; transpose maps ENU specific force to body.
        rot = (
            (cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr),
            (sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr),
            (-sp, cp * sr, cp * cr),
        )
        specific_force_enu = (acceleration_enu[0], acceleration_enu[1],
                              acceleration_enu[2] + self.gravity)
        specific_force_body = tuple(sum(rot[row][col] * specific_force_enu[row]
                                        for row in range(3)) for col in range(3))
        gyro = tuple(state.body_rates[i] + self.gyro_bias[i] +
                     self._normal(0.0, self.noise.gyro_std) for i in range(3))
        accel = tuple(specific_force_body[i] + self.accel_bias[i] +
                      self._normal(0.0, self.noise.accel_std) for i in range(3))
        return {
            "imu": {"gyro_rad_s": gyro, "accel_m_s2": accel},
            "barometer": {"altitude_m": state.position[2] +
                          self._normal(0.0, self.noise.barometer_std)},
            "gnss": {
                "position_enu_m": tuple(state.position[i] +
                    self._normal(0.0, self.noise.gps_position_std) for i in range(3)),
                "velocity_enu_m_s": tuple(state.velocity[i] +
                    self._normal(0.0, self.noise.gps_velocity_std) for i in range(3)),
            },
        }
