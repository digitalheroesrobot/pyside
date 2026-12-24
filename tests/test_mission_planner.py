"""Tests for obstacle-aware 3-D mission route generation."""

import unittest

from hud.simulation.mission_planner import plan_demo_mission
from hud.simulation.navigation_3d import VoxelGrid, line_is_free_3d


class MissionPlannerTests(unittest.TestCase):
    def test_demo_route_passes_corridor_and_waypoints_match_voxels(self):
        path, waypoints = plan_demo_mission()
        blocked = {(4, y, z) for y in range(8) if y != 4 for z in range(6)}
        grid = VoxelGrid(10, 8, 6, blocked)
        self.assertEqual(path[0], (0, 0, 4))
        self.assertEqual(path[-1], (8, 6, 4))
        self.assertTrue(
            all(line_is_free_3d(grid, a, b) for a, b in zip(path, path[1:]))
        )
        self.assertEqual(len(waypoints), len(path) - 1)
        self.assertEqual(waypoints[-1], (4.0, 3.0, 2.0))

    def test_invalid_cell_size_is_rejected(self):
        with self.assertRaises(ValueError):
            plan_demo_mission(0)


if __name__ == "__main__":
    unittest.main()
