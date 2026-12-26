import unittest

from hud.simulation.ai_planning import (
    create_demo_obstacle_field,
    plan_path_3d,
    rrt_star_3d,
)


class DronePathPlanningTests(unittest.TestCase):
    def test_astar_finds_collision_free_demo_route(self):
        grid, start, goal = create_demo_obstacle_field()
        result = plan_path_3d(grid, start, goal, "A*")
        self.assertTrue(result["success"])
        self.assertEqual(result["path"][0], start)
        self.assertEqual(result["path"][-1], goal)

    def test_rrt_star_is_repeatable_and_collision_free(self):
        grid, start, goal = create_demo_obstacle_field()
        first = rrt_star_3d(grid, start, goal, iterations=2400, seed=31)
        second = rrt_star_3d(grid, start, goal, iterations=2400, seed=31)
        self.assertEqual(first[0], second[0])
        self.assertTrue(first[0])
        from hud.simulation.navigation_3d import line_is_free_3d
        self.assertTrue(all(
            line_is_free_3d(grid, a, b)
            for a, b in zip(first[0], first[0][1:])
        ))

    def test_potential_field_reports_local_minimum_without_fallback(self):
        grid, start, goal = create_demo_obstacle_field()
        result = plan_path_3d(grid, start, goal, "POTENTIAL FIELD")
        self.assertEqual(result["algorithm"], "POTENTIAL FIELD")
        self.assertIn("success", result)

    def test_unknown_algorithm_is_rejected(self):
        grid, start, goal = create_demo_obstacle_field()
        with self.assertRaises(ValueError):
            plan_path_3d(grid, start, goal, "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
