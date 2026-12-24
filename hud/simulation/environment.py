"""Wind and battery models for reproducible UAV simulation lessons."""

from dataclasses import dataclass
import math
import random


@dataclass(frozen=True)
class BatteryState:
    state_of_charge: float
    current_a: float
    open_circuit_voltage_v: float
    terminal_voltage_v: float
    power_w: float
    remaining_time_s: float


class WindModel:
    """Mean ENU wind plus sinusoidal gusts and seeded turbulence."""

    def __init__(
        self,
        mean_enu=(0.0, 0.0, 0.0),
        gust_amplitude=(0.0, 0.0, 0.0),
        gust_frequency_hz=(0.1, 0.13, 0.07),
        turbulence_std=0.0,
        seed=11,
    ):
        self.mean = self._vector(mean_enu, "mean wind")
        self.amplitude = self._vector(gust_amplitude, "gust amplitude")
        self.frequency = self._vector(gust_frequency_hz, "gust frequency")
        if any(v < 0 for v in self.frequency):
            raise ValueError("gust frequencies must be non-negative")
        if not math.isfinite(turbulence_std) or turbulence_std < 0:
            raise ValueError("turbulence standard deviation must be non-negative")
        self.turbulence_std = float(turbulence_std)
        self._rng = random.Random(seed)

    @staticmethod
    def _vector(values, name):
        if len(values) != 3:
            raise ValueError(name + " must have three components")
        result = tuple(float(v) for v in values)
        if not all(math.isfinite(v) for v in result):
            raise ValueError(name + " must be finite")
        return result

    def sample(self, time_s):
        if not math.isfinite(time_s) or time_s < 0:
            raise ValueError("time must be finite and non-negative")
        return tuple(
            self.mean[i]
            + self.amplitude[i] * math.sin(2.0 * math.pi * self.frequency[i] * time_s)
            + self._rng.gauss(0.0, self.turbulence_std)
            for i in range(3)
        )


class BatteryModel:
    """Coulomb-counting battery model with linear OCV and resistive voltage sag."""

    def __init__(
        self,
        capacity_ah=5.0,
        nominal_voltage_v=14.8,
        empty_voltage_v=13.2,
        full_voltage_v=16.8,
        internal_resistance_ohm=0.045,
        initial_soc=1.0,
    ):
        values = (
            capacity_ah,
            nominal_voltage_v,
            empty_voltage_v,
            full_voltage_v,
            internal_resistance_ohm,
            initial_soc,
        )
        if not all(math.isfinite(v) for v in values):
            raise ValueError("battery parameters must be finite")
        if (
            capacity_ah <= 0
            or empty_voltage_v <= 0
            or full_voltage_v <= empty_voltage_v
            or internal_resistance_ohm < 0
            or not 0 <= initial_soc <= 1
        ):
            raise ValueError("invalid battery parameters")
        self.capacity_ah = float(capacity_ah)
        self.empty_voltage_v = float(empty_voltage_v)
        self.full_voltage_v = float(full_voltage_v)
        self.internal_resistance_ohm = float(internal_resistance_ohm)
        self.state_of_charge = float(initial_soc)
        self.nominal_voltage_v = float(nominal_voltage_v)

    def update(self, current_a, dt):
        if not math.isfinite(current_a) or current_a < 0:
            raise ValueError("current must be finite and non-negative")
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("dt must be finite and positive")
        used_fraction = current_a * dt / (self.capacity_ah * 3600.0)
        self.state_of_charge = max(0.0, self.state_of_charge - used_fraction)
        ocv = self.empty_voltage_v + self.state_of_charge * (
            self.full_voltage_v - self.empty_voltage_v
        )
        terminal = max(0.0, ocv - self.internal_resistance_ohm * current_a)
        remaining = (
            self.state_of_charge * self.capacity_ah * 3600.0 / current_a
            if current_a > 1e-9
            else math.inf
        )
        return BatteryState(
            self.state_of_charge,
            current_a,
            ocv,
            terminal,
            terminal * current_a,
            remaining,
        )
