"""Regression tests for the 15-state error-state navigation EKF."""

import math
import unittest

from hud.simulation.ekf import ErrorStateEKF


class ErrorStateEKFTests(unittest.TestCase):
    def test_stationary_imu_keeps_level_and_position(self):
        ekf = ErrorStateEKF(initial_position_std=0.1, initial_velocity_std=0.1)
        for _ in range(200):
            ekf.propagate((0, 0, 0), (0, 0, 9.80665), 0.005)
        self.assertAlmostEqual(ekf.position[2], 0.0, places=7)
        self.assertAlmostEqual(ekf.velocity[2], 0.0, places=7)
        self.assertAlmostEqual(ekf.euler()[0], 0.0, places=7)

    def test_gnss_updates_position_and_velocity(self):
        ekf = ErrorStateEKF(initial_position=(0, 0, 0), initial_velocity=(0, 0, 0))
        ekf.update_gnss((10, -4, 3), (2, 1, 0.5), position_std=0.1, velocity_std=0.1)
        self.assertGreater(ekf.position[0], 9.0)
        self.assertLess(ekf.position[1], -3.0)
        self.assertGreater(ekf.velocity[0], 1.0)

    def test_barometer_corrects_altitude(self):
        ekf = ErrorStateEKF(initial_position=(0, 0, 0))
        ekf.update_barometer(12.0, altitude_std=0.1)
        self.assertGreater(ekf.position[2], 11.0)

    def test_magnetometer_corrects_heading(self):
        ekf = ErrorStateEKF()
        # A level body with north-pointing horizontal magnetic field.
        ekf.update_magnetometer((1, 0, 0), heading_std=0.05)
        self.assertAlmostEqual(ekf.euler()[2], 0.0, places=5)

    def test_bias_states_are_estimated_from_gnss_residual(self):
        ekf = ErrorStateEKF(initial_position_std=0.2, initial_velocity_std=0.2)
        for _ in range(20):
            ekf.propagate((0, 0, 0), (0, 0, 9.80665), 0.01)
            ekf.update_gnss((0, 0, 0), (0, 0, 0), 0.1, 0.1)
        self.assertTrue(all(math.isfinite(v) for v in ekf.accel_bias + ekf.gyro_bias))

    def test_covariance_stays_symmetric_and_positive_diagonal(self):
        ekf = ErrorStateEKF()
        for _ in range(100):
            ekf.propagate((0.01, -0.02, 0.03), (0, 0, 9.80665), 0.005)
        for i in range(15):
            self.assertGreaterEqual(ekf.P[i][i], 0)
            for j in range(15):
                self.assertAlmostEqual(ekf.P[i][j], ekf.P[j][i], places=10)

    def test_rank_one_covariance_update_matches_joseph_form(self):
        ekf = ErrorStateEKF()
        covariance = [row[:] for row in ekf.P]
        observation = [0.0] * ekf.DIM
        observation[2] = 0.6
        observation[7] = -0.2
        residual = 1.25
        variance = 0.04

        covariance_times_h = [
            sum(
                covariance[row][column] * observation[column]
                for column in range(ekf.DIM)
            )
            for row in range(ekf.DIM)
        ]
        innovation = variance + sum(
            observation[index] * covariance_times_h[index] for index in range(ekf.DIM)
        )
        gain = [value / innovation for value in covariance_times_h]
        transition = [
            [
                float(row == column) - gain[row] * observation[column]
                for column in range(ekf.DIM)
            ]
            for row in range(ekf.DIM)
        ]
        left_product = [
            [
                sum(transition[row][k] * covariance[k][column] for k in range(ekf.DIM))
                for column in range(ekf.DIM)
            ]
            for row in range(ekf.DIM)
        ]
        expected = [
            [
                sum(
                    left_product[row][k] * transition[column][k] for k in range(ekf.DIM)
                )
                + gain[row] * variance * gain[column]
                for column in range(ekf.DIM)
            ]
            for row in range(ekf.DIM)
        ]

        ekf._scalar_update(observation, residual, variance)

        for row in range(ekf.DIM):
            for column in range(ekf.DIM):
                self.assertAlmostEqual(
                    ekf.P[row][column], expected[row][column], places=11
                )

    def test_measurement_updates_keep_covariance_symmetric(self):
        ekf = ErrorStateEKF()
        for _ in range(20):
            ekf.update_gnss((1.0, -0.5, 2.0), (0.1, 0.0, -0.1))
            ekf.update_barometer(2.0)
            ekf.update_magnetometer((1.0, 0.0, 0.0))
        for row in range(ekf.DIM):
            self.assertGreaterEqual(ekf.P[row][row], 0.0)
            for column in range(ekf.DIM):
                self.assertTrue(math.isfinite(ekf.P[row][column]))
                self.assertAlmostEqual(
                    ekf.P[row][column], ekf.P[column][row], places=10
                )

    def test_snapshot_exposes_navigation_uncertainty(self):
        snapshot = ErrorStateEKF().snapshot()
        for key in (
            "position_std_m",
            "velocity_std_m_s",
            "attitude_std_rad",
        ):
            self.assertEqual(len(snapshot[key]), 3)
            self.assertTrue(all(math.isfinite(value) for value in snapshot[key]))
            self.assertTrue(all(value >= 0.0 for value in snapshot[key]))

    def test_rejects_invalid_initial_quaternion(self):
        with self.assertRaises(ValueError):
            ErrorStateEKF(initial_quaternion=(1, 0, 0))
        with self.assertRaises(ValueError):
            ErrorStateEKF(initial_quaternion=(1, 0, float("nan"), 0))

    def test_rejects_invalid_inputs(self):
        ekf = ErrorStateEKF()
        with self.assertRaises(ValueError):
            ekf.propagate((0, 0, 0), (0, 0, 9.8), 0)
        with self.assertRaises(ValueError):
            ekf.update_barometer(float("nan"))


if __name__ == "__main__":
    unittest.main()
