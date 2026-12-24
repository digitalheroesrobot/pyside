"""Regression tests for the teaching quadrotor physics model."""
import unittest

from hud.simulation.quadrotor import QuadrotorSimulator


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
        self.assertTrue(all(0.0 < rpm < sim.p.max_rotor_speed for rpm in sim.state.motor_omega))

    def test_ground_contact_prevents_negative_altitude(self):
        sim = QuadrotorSimulator()
        sim.arm(True)
        sim.set_command(0.0)
        for _ in range(100):
            state = sim.step(0.005)
        self.assertGreaterEqual(state.position[2], 0.0)

    def test_invalid_timestep_is_rejected(self):
        sim = QuadrotorSimulator()
        with self.assertRaises(ValueError):
            sim.step(0.1)


if __name__ == "__main__":
    unittest.main()
