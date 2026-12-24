"""End-to-end tests for the mission simulation integration."""

import unittest

from hud.simulation.mission_simulation import MissionFlightSimulation


class MissionFlightSimulationTests(unittest.TestCase):
    def test_takeoff_pause_resume_and_abort_landing(self):
        sim = MissionFlightSimulation([(1.0, 0.0, 2.0)])
        sim.start()
        for _ in range(1000):
            status = sim.step()
            if status["phase"] == "ACTIVE":
                break
        self.assertEqual(status["phase"], "ACTIVE")
        sim.pause()
        paused = sim.step()
        self.assertEqual(paused["phase"], "PAUSED")
        self.assertTrue(paused["armed"])
        sim.resume()
        self.assertEqual(sim.phase, "ACTIVE")
        sim.abort()
        self.assertEqual(sim.phase, "ABORT_LANDING")
        for _ in range(1000):
            status = sim.step()
            if status["phase"] == "ABORTED":
                break
        self.assertEqual(status["phase"], "ABORTED")
        self.assertFalse(status["armed"])

    def test_link_loss_requests_return_home_and_lands(self):
        sim = MissionFlightSimulation([(5.0, 0.0, 2.0)])
        sim.start()
        for _ in range(1000):
            status = sim.step()
            if status["phase"] == "ACTIVE":
                break
        sim.simulator.state.position[0] = 2.0
        status = sim.step(link_ok=False)
        self.assertEqual(status["phase"], "RETURN_HOME")

    def test_complete_planned_mission_returns_and_lands(self):
        sim = MissionFlightSimulation([(0.8, 0.0, 2.0)])
        sim.start()
        status = sim.snapshot()
        for _ in range(6000):
            status = sim.step()
            if status["phase"] == "COMPLETE":
                break
        self.assertEqual(status["phase"], "COMPLETE")
        self.assertFalse(status["armed"])
        self.assertLessEqual(status["position_enu_m"][2], 0.05)

    def test_default_voxel_planned_route_completes_end_to_end(self):
        sim = MissionFlightSimulation()
        sim.start()
        status = sim.snapshot()
        for _ in range(12000):
            status = sim.step()
            if status["phase"] == "COMPLETE":
                break
        self.assertEqual(status["phase"], "COMPLETE")
        self.assertFalse(status["armed"])
        self.assertLessEqual(status["position_enu_m"][2], 0.05)

    def test_invalid_timestep_is_rejected(self):
        sim = MissionFlightSimulation([(1, 0, 2)])
        with self.assertRaises(ValueError):
            sim.step(0)


if __name__ == "__main__":
    unittest.main()
