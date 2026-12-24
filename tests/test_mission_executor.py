"""Tests for guarded waypoint mission execution and failsafe transitions."""

import unittest

from hud.simulation.mission import MissionExecutor


class MissionExecutorTests(unittest.TestCase):
    def make_mission(self):
        return MissionExecutor(
            [(1, 0, 2), (2, 0, 2)],
            home=(0, 0, 0),
            acceptance_radius=0.25,
            max_arrival_speed=0.2,
        )

    def test_waypoint_advances_only_inside_radius_and_speed_limit(self):
        mission = self.make_mission()
        mission.start()
        status = mission.update((1, 0, 2), (1, 0, 0))
        self.assertEqual(status.waypoint_index, 0)
        status = mission.update((1, 0, 2), (0, 0, 0))
        self.assertEqual(status.waypoint_index, 1)
        self.assertEqual(status.target, (2.0, 0.0, 2.0))

    def test_pause_and_resume_are_guarded(self):
        mission = self.make_mission()
        with self.assertRaises(RuntimeError):
            mission.pause()
        mission.start()
        mission.pause()
        self.assertEqual(mission.update((0, 0, 0), (0, 0, 0)).state, "PAUSED")
        mission.resume()
        self.assertEqual(mission.state, "ACTIVE")

    def test_link_loss_and_low_battery_trigger_rtl(self):
        for kwargs in ({"link_ok": False}, {"battery_fraction": 0.1}):
            mission = self.make_mission()
            mission.start()
            status = mission.update((2, 0, 1), (0, 0, 0), **kwargs)
            self.assertEqual(status.state, "RETURN_HOME")
            self.assertEqual(status.target, (0.0, 0.0, 0.0))

    def test_gnss_loss_holds_current_position(self):
        mission = self.make_mission()
        mission.start()
        status = mission.update((3, 4, 5), (0, 0, 0), gnss_ok=False)
        self.assertEqual(status.state, "HOLD")
        self.assertEqual(status.target, (3.0, 4.0, 5.0))
        mission.resume()
        self.assertEqual(mission.state, "ACTIVE")

    def test_geofence_breach_requests_rtl(self):
        mission = MissionExecutor([(1, 0, 2)], geofence_radius=5)
        mission.start()
        status = mission.update((8, 0, 2), (0, 0, 0))
        self.assertEqual(status.state, "RETURN_HOME")

    def test_return_home_is_horizontal_before_landing(self):
        mission = self.make_mission()
        mission.start()
        mission.request_return_home()
        status = mission.update((0, 0, 2), (0, 0, 0))
        self.assertEqual(status.state, "LANDING")

    def test_return_home_and_landing_confirmation(self):
        mission = self.make_mission()
        mission.start()
        mission.request_return_home()
        status = mission.update((0, 0, 0), (0, 0, 0))
        self.assertEqual(status.state, "LANDING")
        self.assertFalse(mission.confirm_landed(0.3, 0.0))
        self.assertTrue(mission.confirm_landed(0.02, 0.05))
        self.assertEqual(mission.state, "COMPLETE")

    def test_invalid_plan_is_rejected(self):
        with self.assertRaises(ValueError):
            MissionExecutor([])
        with self.assertRaises(ValueError):
            MissionExecutor([(float("nan"), 0, 0)])


if __name__ == "__main__":
    unittest.main()
