"""Regression tests for 3-D voxel A* and collision-safe smoothing."""

import unittest

from hud.simulation.navigation_3d import (
    VoxelGrid,
    astar_3d,
    line_is_free_3d,
    smooth_path_3d,
)


class VoxelNavigationTests(unittest.TestCase):
    def test_straight_diagonal_path_is_optimal(self):
        grid = VoxelGrid(5, 5, 5)
        path = astar_3d(grid, (0, 0, 0), (4, 4, 4))
        self.assertEqual(path[0], (0, 0, 0))
        self.assertEqual(path[-1], (4, 4, 4))
        self.assertAlmostEqual(
            sum(
                ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2) ** 0.5
                for a, b in zip(path, path[1:])
            ),
            4 * (3**0.5),
        )

    def test_routes_around_a_vertical_wall(self):
        blocked = {(2, y, z) for y in range(5) for z in range(4)}
        grid = VoxelGrid(6, 5, 5, blocked)
        path = astar_3d(grid, (0, 2, 1), (5, 2, 1))
        self.assertTrue(path)
        self.assertEqual(path[0], (0, 2, 1))
        self.assertEqual(path[-1], (5, 2, 1))
        self.assertTrue(all(grid.is_free(cell) for cell in path))

    def test_prevents_three_axis_corner_cutting(self):
        grid = VoxelGrid(2, 2, 2, {(1, 0, 0), (0, 1, 0), (0, 0, 1)})
        self.assertEqual(astar_3d(grid, (0, 0, 0), (1, 1, 1)), [])

    def test_unreachable_goal_returns_empty(self):
        blocked = {(1, y, z) for y in range(3) for z in range(3)}
        grid = VoxelGrid(3, 3, 3, blocked)
        self.assertEqual(astar_3d(grid, (0, 1, 1), (2, 1, 1)), [])

    def test_smoothing_preserves_clearance(self):
        grid = VoxelGrid(7, 5, 4, {(3, y, 1) for y in range(1, 4)})
        path = astar_3d(grid, (0, 0, 0), (6, 0, 0))
        smooth = smooth_path_3d(grid, path)
        self.assertEqual(smooth[0], path[0])
        self.assertEqual(smooth[-1], path[-1])
        for a, b in zip(smooth, smooth[1:]):
            self.assertTrue(line_is_free_3d(grid, a, b))

    def test_rejects_invalid_grid_and_blocked_endpoint(self):
        with self.assertRaises(ValueError):
            VoxelGrid(2, 0, 2)
        grid = VoxelGrid(3, 3, 3, {(0, 0, 0)})
        with self.assertRaises(ValueError):
            astar_3d(grid, (0, 0, 0), (2, 2, 2))


if __name__ == "__main__":
    unittest.main()
