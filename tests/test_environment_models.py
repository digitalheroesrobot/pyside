"""Tests for wind and battery energy models."""

import unittest

from hud.simulation.environment import BatteryModel, WindModel


class EnvironmentModelTests(unittest.TestCase):
    def test_wind_mean_and_gust_are_deterministic(self):
        wind = WindModel(
            mean_enu=(2, 0, 0),
            gust_amplitude=(1, 0, 0),
            gust_frequency_hz=(0.25, 0, 0),
            seed=3,
        )
        self.assertAlmostEqual(wind.sample(1.0)[0], 3.0)
        a = WindModel(mean_enu=(1, 2, 3), turbulence_std=0.1, seed=9)
        b = WindModel(mean_enu=(1, 2, 3), turbulence_std=0.1, seed=9)
        self.assertEqual(a.sample(0.1), b.sample(0.1))

    def test_wind_rejects_invalid_time(self):
        with self.assertRaises(ValueError):
            WindModel().sample(-1)

    def test_battery_coulomb_counting_and_voltage_sag(self):
        battery = BatteryModel(
            capacity_ah=5, initial_soc=1.0, internal_resistance_ohm=0.05
        )
        state = battery.update(10, 360)
        self.assertAlmostEqual(state.state_of_charge, 0.8)
        self.assertAlmostEqual(state.open_circuit_voltage_v, 16.8 - 0.2 * 3.6)
        self.assertAlmostEqual(
            state.terminal_voltage_v, state.open_circuit_voltage_v - 0.5
        )
        self.assertGreater(state.remaining_time_s, 0)

    def test_battery_depletes_without_negative_soc(self):
        battery = BatteryModel(capacity_ah=1, initial_soc=0.01)
        state = battery.update(10, 3600)
        self.assertEqual(state.state_of_charge, 0.0)
        self.assertEqual(state.remaining_time_s, 0.0)

    def test_battery_rejects_invalid_inputs(self):
        battery = BatteryModel()
        for current, dt in ((-1, 1), (1, 0), (float("nan"), 1)):
            with self.subTest(current=current, dt=dt), self.assertRaises(ValueError):
                battery.update(current, dt)


if __name__ == "__main__":
    unittest.main()
