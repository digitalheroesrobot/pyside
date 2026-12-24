"""Tests for deterministic stochastic sensor models."""

import unittest

from hud.simulation.quadrotor import QuadrotorState
from hud.simulation.sensors import SensorNoise, SensorSuite


class SensorSuiteTests(unittest.TestCase):
    def test_seed_reproduces_complete_measurements(self):
        state = QuadrotorState()
        first = SensorSuite(seed=42).sample(state, (0.0, 0.0, 0.0))
        second = SensorSuite(seed=42).sample(state, (0.0, 0.0, 0.0))
        self.assertEqual(first, second)

    def test_level_stationary_accelerometer_reads_gravity(self):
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
        sample = SensorSuite(noise=noise).sample(QuadrotorState(), (0.0, 0.0, 0.0))
        self.assertAlmostEqual(sample["imu"]["accel_m_s2"][2], 9.80665)
        self.assertAlmostEqual(sample["imu"]["accel_m_s2"][0], 0.0)

    def test_magnetometer_changes_with_heading(self):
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
        state = QuadrotorState()
        suite = SensorSuite(noise=noise)
        north = suite.sample(state, (0, 0, 0))["magnetometer"]["field_body"]
        state.euler[2] = 1.5707963267948966
        east = suite.sample(state, (0, 0, 0))["magnetometer"]["field_body"]
        self.assertNotAlmostEqual(north[0], east[0])

    def test_bias_random_walk_is_seedable_and_persistent(self):
        a, b = SensorSuite(seed=5), SensorSuite(seed=5)
        state = QuadrotorState()
        a.sample(state, (0, 0, 0), dt=0.01)
        b.sample(state, (0, 0, 0), dt=0.01)
        self.assertEqual(a.gyro_bias, b.gyro_bias)
        self.assertTrue(any(value != 0.0 for value in a.gyro_bias))

    def test_invalid_timestep_is_rejected(self):
        with self.assertRaises(ValueError):
            SensorSuite().sample(QuadrotorState(), (0, 0, 0), dt=0.0)


if __name__ == "__main__":
    unittest.main()
