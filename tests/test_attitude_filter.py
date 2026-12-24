"""Tests for complementary attitude estimation and compass correction."""

import unittest

from hud.simulation.estimation import ComplementaryAttitudeFilter
from hud.simulation.quadrotor import QuadrotorState
from hud.simulation.sensors import SensorNoise, SensorSuite


class ComplementaryFilterTests(unittest.TestCase):
    def test_roll_pitch_converge_to_accelerometer_tilt(self):
        filt = ComplementaryAttitudeFilter(time_constant=0.1)
        for _ in range(200):
            result = filt.update((0, 0, 0), (0, 0, 9.80665), 0.01)
        self.assertAlmostEqual(result[0], 0.0, places=8)
        self.assertAlmostEqual(result[1], 0.0, places=8)

    def test_yaw_integrates_gyro_without_compass(self):
        filt = ComplementaryAttitudeFilter()
        result = filt.update((0, 0, 0.5), (0, 0, 9.80665), 0.02)
        self.assertAlmostEqual(result[2], 0.01)

    def test_magnetometer_corrects_yaw_drift(self):
        noise = SensorNoise(
            gyro_std=0,
            accel_std=0,
            barometer_std=0,
            gps_position_std=0,
            gps_velocity_std=0,
            gyro_bias_walk_std=0,
            accel_bias_walk_std=0,
            magnetometer_std=0,
        )
        truth = QuadrotorState()
        truth.euler[2] = 1.0
        sample = SensorSuite(noise=noise).sample(truth, (0, 0, 0))
        filt = ComplementaryAttitudeFilter(time_constant=0.1)
        before = abs(filt.yaw - truth.euler[2])
        result = filt.update(
            sample["imu"]["gyro_rad_s"],
            sample["imu"]["accel_m_s2"],
            0.01,
            sample["magnetometer"]["field_body"],
        )
        self.assertLess(abs(result[2] - truth.euler[2]), before)

    def test_magnetometer_rejects_invalid_samples(self):
        filt = ComplementaryAttitudeFilter()
        with self.assertRaises(ValueError):
            filt.update((0, 0, 0), (0, 0, 9.8), 0.01, (1, 2))


if __name__ == "__main__":
    unittest.main()
