"""Automated checks for the educational reference exercise answers."""
import math
import unittest

from education.drone_engineering_exercises import (
    battery_power, complementary_angle_step, distance_3d,
    euler_to_quaternion, hover_rotor_speed, inside_cylindrical_geofence,
    link_margin_db, matrix_rotate, minimum_turn_radius,
    motor_first_order_step, normalize_vector, pid_step, quaternion_rotate,
    remaining_flight_time_seconds, rotation_matrix_zyx, rotor_thrust,
    vector_norm, waypoint_velocity_command,
)


class DroneEngineeringExerciseTests(unittest.TestCase):
    def test_vector_normalization(self):
        self.assertEqual(normalize_vector((3, 4, 0)), (0.6, 0.8, 0.0))
        self.assertAlmostEqual(vector_norm((3, 4, 0)), 5)
        with self.assertRaises(ValueError):
            normalize_vector((0, 0, 0))

    def test_quaternion_and_matrix_rotations_agree(self):
        angles = (0.2, -0.3, 1.1)
        vector = (0.4, -1.2, 2.0)
        q = euler_to_quaternion(*angles)
        q_result = quaternion_rotate(q, vector)
        m_result = matrix_rotate(rotation_matrix_zyx(*angles), vector)
        for actual, expected in zip(q_result, m_result):
            self.assertAlmostEqual(actual, expected, places=10)

    def test_hover_speed_and_rotor_thrust_balance_weight(self):
        mass, gravity, coefficient = 1.4, 9.80665, 1.9e-5
        speed = hover_rotor_speed(mass, gravity, coefficient)
        self.assertAlmostEqual(4*rotor_thrust(coefficient, speed),
                               mass*gravity, places=10)

    def test_motor_step_is_monotonic_and_bounded(self):
        speed = motor_first_order_step(0, 500, 0.01, 0.05)
        self.assertGreater(speed, 0)
        self.assertLess(speed, 500)

    def test_pid_integral_clamp(self):
        output, integral = pid_step(10, 0, 0, 0.1, 1, 1, 0, integral_limit=0.2)
        self.assertAlmostEqual(integral, 0.2)
        self.assertAlmostEqual(output, 10.2)

    def test_angle_filter_crosses_pi_without_long_rotation(self):
        result = complementary_angle_step(math.pi-0.02, 0, -math.pi+0.02,
                                          0.01, 0.1)
        self.assertGreater(abs(result), 3.0)

    def test_waypoint_command_respects_speed_limit(self):
        command = waypoint_velocity_command((0, 0, 0), (0, 0, 0),
                                            (10, 10, 0), 1, 0, 2)
        self.assertAlmostEqual(vector_norm(command), 2)

    def test_energy_and_endurance_units(self):
        self.assertEqual(battery_power(22.2, 10), 222)
        self.assertAlmostEqual(remaining_flight_time_seconds(5, 10, 0.2), 1440)

    def test_geofence_and_geometry(self):
        self.assertTrue(inside_cylindrical_geofence((1, 1, 20), (0, 0), 2, 5, 30))
        self.assertFalse(inside_cylindrical_geofence((3, 0, 20), (0, 0), 2, 5, 30))
        self.assertAlmostEqual(distance_3d((0, 0, 0), (1, 2, 2)), 3)
        self.assertAlmostEqual(minimum_turn_radius(10, 5), 20)

    def test_link_margin(self):
        self.assertEqual(link_margin_db(-75, -95), 20)


if __name__ == "__main__":
    unittest.main()
