"""Regression tests for the teaching quadrotor physics model."""

import math
import unittest

from hud.simulation.quadrotor import QuadrotorSimulator
from hud.simulation.sensors import SensorSuite, SensorNoise
from hud.simulation.estimation import ComplementaryAttitudeFilter


class QuadrotorPhysicsTests(unittest.TestCase):
    def test_disarmed_vehicle_has_no_motor_thrust(self):
        sim = QuadrotorSimulator()
        for _ in range(20):
            sim.step(0.005)
        self.assertEqual(sim.state.motor_thrust, [0.0] * 4)

    def test_arming_spins_motors_with_first_order_response(self):
        sim = QuadrotorSimulator()
        sim.arm(True)
        sim.set_command(0.62)
        sim.step(0.005)
        self.assertTrue(
            all(0.0 < rpm < sim.p.max_rotor_speed for rpm in sim.state.motor_omega)
        )

    def test_wind_changes_air_relative_drag(self):
        sim = QuadrotorSimulator()
        sim.state.position[2] = 1.0
        sim.set_wind_velocity((5.0, 0.0, 0.0))
        sim.step(0.005)
        self.assertGreater(sim.state.velocity[0], 0.0)

    def test_wind_rejects_invalid_vector(self):
        sim = QuadrotorSimulator()
        with self.assertRaises(ValueError):
            sim.set_wind_velocity((1.0, float("nan"), 0.0))

    def test_ground_contact_prevents_negative_altitude(self):
        sim = QuadrotorSimulator()
        sim.arm(True)
        sim.set_command(0.0)
        for _ in range(100):
            state = sim.step(0.005)
        self.assertGreaterEqual(state.position[2], 0.0)

    def test_invalid_timestep_is_rejected(self):
        sim = QuadrotorSimulator()
        for dt in (0.0, -0.001, 0.1, float("nan"), float("inf")):
            with self.subTest(dt=dt), self.assertRaises(ValueError):
                sim.step(dt)

    def test_hover_allocation_is_symmetric(self):
        sim = QuadrotorSimulator()
        thrust = sim.p.mass * sim.p.gravity
        omega_sq = sim._allocate_rotors(thrust, 0.0, 0.0, 0.0)
        self.assertEqual(len(omega_sq), 4)
        self.assertTrue(
            all(math.isclose(v, omega_sq[0], rel_tol=1e-12) for v in omega_sq)
        )
        reconstructed = sum(sim.p.thrust_coefficient * v for v in omega_sq)
        self.assertAlmostEqual(reconstructed, thrust, places=9)

    def test_mixer_reconstructs_requested_torques_without_saturation(self):
        sim = QuadrotorSimulator()
        requested = (0.08, -0.05, 0.0008)
        omega_sq = sim._allocate_rotors(17.0, *requested)
        thrusts = [sim.p.thrust_coefficient * value for value in omega_sq]
        arm = sim.p.arm_length / math.sqrt(2.0)
        ratio = sim.p.torque_coefficient / sim.p.thrust_coefficient
        actual = (
            arm * (thrusts[0] + thrusts[1] - thrusts[2] - thrusts[3]),
            arm * (-thrusts[0] + thrusts[1] + thrusts[2] - thrusts[3]),
            ratio * (-thrusts[0] + thrusts[1] - thrusts[2] + thrusts[3]),
        )
        for measured, expected in zip(actual, requested):
            self.assertAlmostEqual(measured, expected, places=9)

    def test_body_rate_to_euler_rate_at_level_attitude(self):
        rates = QuadrotorSimulator._body_rates_to_euler_rates(
            0.0, 0.0, (0.1, -0.2, 0.3)
        )
        self.assertEqual(rates, (0.1, -0.2, 0.3))

    def test_body_rate_to_euler_rate_accounts_for_current_attitude(self):
        roll, pitch = 0.4, -0.3
        p, q, r = 0.1, 0.2, -0.15
        rates = QuadrotorSimulator._body_rates_to_euler_rates(roll, pitch, (p, q, r))
        expected_roll = (
            p
            + math.sin(roll) * math.tan(pitch) * q
            + math.cos(roll) * math.tan(pitch) * r
        )
        expected_pitch = math.cos(roll) * q - math.sin(roll) * r
        expected_yaw = (math.sin(roll) * q + math.cos(roll) * r) / math.cos(pitch)
        for actual, expected in zip(
            rates, (expected_roll, expected_pitch, expected_yaw)
        ):
            self.assertAlmostEqual(actual, expected, places=12)

    def test_non_finite_commands_are_rejected(self):
        sim = QuadrotorSimulator()
        sim.arm(True)
        with self.assertRaises(ValueError):
            sim.set_command(float("nan"))

    def test_sensor_suite_is_reproducible_with_same_seed(self):
        sim = QuadrotorSimulator()
        a = SensorSuite(seed=42).sample(sim.state, (0.0, 0.0, 0.0))
        b = SensorSuite(seed=42).sample(sim.state, (0.0, 0.0, 0.0))
        self.assertEqual(a, b)

    def test_stationary_imu_reads_gravity_on_body_z(self):
        sim = QuadrotorSimulator()
        sensors = SensorSuite(noise=SensorNoise(0, 0, 0, 0, 0, 0, 0, 0))
        sample = sensors.sample(sim.state, (0.0, 0.0, 0.0))
        ax, ay, az = sample["imu"]["accel_m_s2"]
        self.assertAlmostEqual(ax, 0.0, places=12)
        self.assertAlmostEqual(ay, 0.0, places=12)
        self.assertAlmostEqual(az, sim.p.gravity, places=12)

    def test_sensor_outputs_are_separated_by_type_and_units(self):
        sim = QuadrotorSimulator()
        sample = SensorSuite(seed=3).sample(sim.state, (0.0, 0.0, 0.0))
        self.assertEqual(set(sample), {"imu", "barometer", "gnss", "magnetometer"})
        self.assertEqual(set(sample["imu"]), {"gyro_rad_s", "accel_m_s2"})
        self.assertIn("altitude_m", sample["barometer"])
        self.assertIn("position_enu_m", sample["gnss"])

    def test_complementary_filter_holds_level_under_gravity_only(self):
        estimator = ComplementaryAttitudeFilter()
        for _ in range(200):
            estimate = estimator.update((0.0, 0.0, 0.0), (0.0, 0.0, 9.80665), 0.005)
        for angle in estimate:
            self.assertAlmostEqual(angle, 0.0, places=12)

    def test_complementary_filter_integrates_yaw_rate(self):
        estimator = ComplementaryAttitudeFilter()
        for _ in range(100):
            estimate = estimator.update((0.0, 0.0, 0.2), (0.0, 0.0, 9.80665), 0.01)
        self.assertAlmostEqual(estimate[2], 0.2, places=10)

    def test_complementary_filter_rejects_invalid_timestep(self):
        estimator = ComplementaryAttitudeFilter()
        with self.assertRaises(ValueError):
            estimator.update((0.0, 0.0, 0.0), (0.0, 0.0, 9.8), 0.0)


if __name__ == "__main__":
    unittest.main()
