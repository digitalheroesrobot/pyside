"""Unit tests for occupancy-grid A* and path smoothing."""

import unittest

from hud.simulation.navigation import OccupancyGrid, astar, line_is_free, smooth_path


class AStarNavigationTests(unittest.TestCase):
    def test_finds_path_around_wall(self):
        grid = OccupancyGrid(7, 5, {(3, 0), (3, 1), (3, 2), (3, 3)})
        path = astar(grid, (0, 0), (6, 0))
        self.assertEqual(path[0], (0, 0))
        self.assertEqual(path[-1], (6, 0))
        self.assertTrue(all(grid.is_free(cell) for cell in path))
        self.assertGreater(len(path), 7)

    def test_returns_empty_when_goal_is_unreachable(self):
        grid = OccupancyGrid(3, 3, {(1, 0), (0, 1), (1, 1), (2, 1), (1, 2)})
        self.assertEqual(astar(grid, (0, 0), (2, 2)), [])

    def test_rejects_blocked_start(self):
        grid = OccupancyGrid(3, 3, {(0, 0)})
        with self.assertRaises(ValueError):
            astar(grid, (0, 0), (2, 2))

    def test_diagonal_corner_cutting_is_prevented(self):
        grid = OccupancyGrid(2, 2, {(1, 0), (0, 1)})
        self.assertEqual(astar(grid, (0, 0), (1, 1)), [])

    def test_smoothing_preserves_obstacle_clearance(self):
        grid = OccupancyGrid(6, 5, {(2, 1), (2, 2), (2, 3)})
        path = astar(grid, (0, 0), (5, 0))
        smooth = smooth_path(grid, path)
        self.assertEqual(smooth[0], path[0])
        self.assertEqual(smooth[-1], path[-1])
        for a, b in zip(smooth, smooth[1:]):
            self.assertTrue(line_is_free(grid, a, b))


if __name__ == "__main__":
    unittest.main()
