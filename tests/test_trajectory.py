"""Tests for speed/acceleration-limited waypoint trajectories."""
import math
import unittest

from hud.simulation.trajectory import (
    generate_path_trajectory, generate_segment_trajectory,
)


class TrajectoryTests(unittest.TestCase):
    def test_short_segment_uses_triangular_profile_and_stops(self):
        samples = generate_segment_trajectory((0, 0, 0), (1, 0, 0),
                                              10, 2, 0.01)
        self.assertEqual(samples[0].position, (0.0, 0.0, 0.0))
        self.assertEqual(samples[-1].position, (1.0, 0.0, 0.0))
        self.assertEqual(samples[-1].velocity, (0.0, 0.0, 0.0))
        self.assertLessEqual(max(abs(s.velocity[0]) for s in samples),
                             math.sqrt(2.0) + 1e-9)
        self.assertLessEqual(max(abs(s.acceleration[0]) for s in samples),
                             2.0 + 1e-9)

    def test_long_segment_has_cruise_and_respects_limits(self):
        samples = generate_segment_trajectory((0, 0, 0), (20, 0, 0),
                                              4, 2, 0.01)
        self.assertTrue(any(abs(s.velocity[0] - 4) < 1e-9 for s in samples))
        self.assertLessEqual(max(abs(s.velocity[0]) for s in samples), 4.0+1e-9)
        self.assertLessEqual(max(abs(s.acceleration[0]) for s in samples), 2.0+1e-9)

    def test_diagonal_segment_preserves_direction(self):
        samples = generate_segment_trajectory((0, 0, 0), (3, 4, 0),
                                              2, 1, 0.02)
        for sample in samples[1:-1]:
            self.assertAlmostEqual(sample.position[1] / sample.position[0],
                                   4/3, places=8)

    def test_path_time_is_monotonic_and_junction_is_not_duplicated(self):
        samples = generate_path_trajectory([(0, 0, 0), (1, 0, 0), (1, 2, 0)],
                                           2, 1, 0.02)
        self.assertTrue(all(a.time_s < b.time_s
                            for a, b in zip(samples, samples[1:])))
        self.assertEqual(samples[0].position, (0.0, 0.0, 0.0))
        self.assertEqual(samples[-1].position, (1.0, 2.0, 0.0))
        self.assertEqual(samples[-1].velocity, (0.0, 0.0, 0.0))

    def test_s_curve_respects_speed_acceleration_and_jerk(self):
        from hud.simulation.trajectory import generate_scurve_segment
        dt=0.002
        samples=generate_scurve_segment((0,0,0),(3,0,0),2.0,1.0,2.0,dt)
        self.assertEqual(samples[0].position,(0.0,0.0,0.0))
        self.assertEqual(samples[-1].position,(3.0,0.0,0.0))
        self.assertEqual(samples[-1].velocity,(0.0,0.0,0.0))
        speeds=[math.sqrt(sum(v*v for v in s.velocity)) for s in samples]
        accels=[math.sqrt(sum(v*v for v in s.acceleration)) for s in samples]
        self.assertLessEqual(max(speeds),2.0+1e-6)
        self.assertLessEqual(max(accels),1.0+1e-6)
        jerks=[abs(accels[i]-accels[i-1])/dt for i in range(1,len(accels))]
        self.assertLessEqual(max(jerks),2.0+0.05)

    def test_s_curve_rejects_invalid_jerk(self):
        from hud.simulation.trajectory import generate_scurve_segment
        with self.assertRaises(ValueError):
            generate_scurve_segment((0,0,0),(1,0,0),1,1,0)

    def test_invalid_input_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_segment_trajectory((0, 0), (1, 0), 1, 1)
        with self.assertRaises(ValueError):
            generate_path_trajectory([], 1, 1)


if __name__ == "__main__":
    unittest.main()
