"""Tests for cascaded position and altitude control."""

import unittest

from hud.simulation.quadrotor import QuadrotorSimulator
from hud.simulation.flight_controller import PositionHoldController


class PositionHoldControllerTests(unittest.TestCase):
    def setUp(self):
        self.sim = QuadrotorSimulator()
        self.controller = PositionHoldController(self.sim)
        self.sim.arm(True)
        self.controller.capture_home(self.sim.state)

    def test_hover_commands_approximately_hover_throttle(self):
        self.controller.hold_current(self.sim.state)
        output = self.controller.update(self.sim.state, 0.01)
        expected = (
            self.sim.p.mass
            * self.sim.p.gravity
            / (4 * self.sim.p.thrust_coefficient * self.sim.p.max_rotor_speed**2)
        )
        self.assertAlmostEqual(output.throttle, expected, places=10)
        self.assertAlmostEqual(output.roll, 0.0)
        self.assertAlmostEqual(output.pitch, 0.0)

    def test_position_error_requests_bounded_tilt(self):
        self.sim.state.position[0] = -3.0
        self.controller.position_target = [3.0, 0.0]
        self.controller.altitude_target = 2.0
        self.controller.mode = "HOLD"
        output = self.controller.update(self.sim.state, 0.01)
        self.assertGreater(output.pitch, 0.0)
        self.assertLessEqual(abs(output.pitch), 1.0)
        self.assertLessEqual(abs(output.roll), 1.0)

    def test_vertical_error_increases_throttle(self):
        self.controller.takeoff(self.sim.state, 2.0)
        output = self.controller.update(self.sim.state, 0.01)
        self.assertGreater(output.throttle, 0.0)
        self.assertLessEqual(output.throttle, 1.0)

    def test_rtl_targets_captured_home_and_lands_when_reached(self):
        self.sim.state.position[:] = [4.0, -2.0, 2.0]
        self.controller.capture_home(
            type("State", (), {"position": [0.0, 0.0, 0.0], "euler": [0.0, 0.0, 0.0]})()
        )
        self.controller.return_home(self.sim.state)
        self.assertEqual(self.controller.position_target, [0.0, 0.0])
        self.sim.state.position[:] = [0.05, 0.05, 2.0]
        output = self.controller.update(self.sim.state, 0.01)
        self.assertTrue(output.reached_home)
        self.assertEqual(self.controller.mode, "LAND")

    def test_invalid_dt_is_rejected(self):
        with self.assertRaises(ValueError):
            self.controller.update(self.sim.state, 0.0)

    def test_closed_loop_takeoff_converges_to_altitude_target(self):
        self.controller.takeoff(self.sim.state, 2.0)
        for _ in range(1600):
            output = self.controller.update(self.sim.state, 0.005)
            self.sim.set_command(
                output.throttle, output.roll, output.pitch, output.yaw_rate
            )
            self.sim.step(0.005)
        self.assertAlmostEqual(self.sim.state.position[2], 2.0, delta=0.25)
        self.assertLess(abs(self.sim.state.velocity[2]), 0.25)

    def test_position_hold_reduces_horizontal_error(self):
        self.sim.state.position[:] = [2.0, -1.0, 2.0]
        self.controller.hold_current(self.sim.state)
        self.controller.position_target = [0.0, 0.0]
        initial_error = 2.0**2 + (-1.0) ** 2
        for _ in range(2400):
            output = self.controller.update(self.sim.state, 0.005)
            self.sim.set_command(
                output.throttle, output.roll, output.pitch, output.yaw_rate
            )
            self.sim.step(0.005)
        final_error = self.sim.state.position[0] ** 2 + self.sim.state.position[1] ** 2
        self.assertLess(final_error, initial_error)


if __name__ == "__main__":
    unittest.main()
