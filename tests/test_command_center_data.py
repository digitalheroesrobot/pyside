"""Unit tests for command-center telemetry normalization."""

import unittest

from hud.simulation.command_center_data import normalize_snapshot


class CommandCenterDataTests(unittest.TestCase):
    def test_normalizes_assets_routes_and_zones(self):
        result = normalize_snapshot({
            "assets": [
                {"id": "uav-1", "status": "active", "x": "12.5", "y": 4}
            ],
            "routes": [
                {"asset_id": "uav-1", "points": [[0, 0], [10, 20]]}
            ],
            "zones": [
                {"name": "restricted", "x": 4, "y": 5, "radius": 30}
            ],
        }, source="ROS2")

        self.assertEqual(result["assets"][0]["status"], "ACTIVE")
        self.assertEqual(result["assets"][0]["x"], 12.5)
        self.assertEqual(result["routes"][0]["points"], [[0.0, 0.0], [10.0, 20.0]])
        self.assertEqual(result["zones"][0]["severity"], "CAUTION")
        self.assertEqual(result["source"], "ROS2")
        self.assertTrue(result["received_at"])

    def test_skips_invalid_assets_and_short_routes(self):
        result = normalize_snapshot({
            "assets": [{"status": "ACTIVE"}, None],
            "routes": [{"points": [[1, 2]]}],
            "zones": [{"name": "incomplete", "x": 1}],
        })
        self.assertEqual(result["assets"], [])
        self.assertEqual(result["routes"], [])
        self.assertEqual(result["zones"], [])

    def test_rejects_non_dictionary_payload(self):
        with self.assertRaises(TypeError):
            normalize_snapshot([])


if __name__ == "__main__":
    unittest.main()
