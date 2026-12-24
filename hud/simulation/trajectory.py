"""Time-parameterized, rest-to-rest trajectories for geometric waypoint paths.

Each segment uses a trapezoidal or triangular speed profile. The planner
respects scalar speed/acceleration limits but stops at every waypoint and does
not impose jerk, attitude, motor, wind, or obstacle-clearance constraints.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class TrajectorySample:
    time_s: float
    position: tuple
    velocity: tuple
    acceleration: tuple


def generate_segment_trajectory(start, end, max_speed, max_acceleration,
                                 sample_period=0.02):
    """Generate a straight-line rest-to-rest segment with bounded speed/accel."""
    start, end = tuple(float(v) for v in start), tuple(float(v) for v in end)
    if len(start) != 3 or len(end) != 3:
        raise ValueError("segment endpoints must be 3-D")
    if not all(math.isfinite(v) for v in start + end):
        raise ValueError("segment endpoints must be finite")
    if (not math.isfinite(max_speed) or not math.isfinite(max_acceleration) or
            not math.isfinite(sample_period) or max_speed <= 0 or
            max_acceleration <= 0 or sample_period <= 0):
        raise ValueError("speed, acceleration and sample period must be positive")
    delta = tuple(end[i] - start[i] for i in range(3))
    distance = math.sqrt(sum(v*v for v in delta))
    if distance <= 1e-12:
        zero = (0.0, 0.0, 0.0)
        return [TrajectorySample(0.0, start, zero, zero)]
    direction = tuple(v / distance for v in delta)
    accel_time_to_max = max_speed / max_acceleration
    distance_to_max = max_speed * accel_time_to_max
    if distance >= distance_to_max:
        peak_speed = max_speed
        accel_time = accel_time_to_max
        cruise_time = (distance - distance_to_max) / max_speed
    else:
        accel_time = math.sqrt(distance / max_acceleration)
        peak_speed = max_acceleration * accel_time
        cruise_time = 0.0
    total_time = 2.0 * accel_time + cruise_time
    sample_count = int(math.ceil(total_time / sample_period))
    times = [min(i * sample_period, total_time)
             for i in range(sample_count + 1)]
    if times[-1] != total_time:
        times.append(total_time)

    samples = []
    accel_distance = 0.5 * max_acceleration * accel_time ** 2
    cruise_distance = peak_speed * cruise_time
    for time_s in times:
        if time_s <= accel_time:
            along = 0.5 * max_acceleration * time_s ** 2
            speed = max_acceleration * time_s
            accel = max_acceleration
        elif time_s <= accel_time + cruise_time:
            tau = time_s - accel_time
            along = accel_distance + peak_speed * tau
            speed = peak_speed
            accel = 0.0
        else:
            tau = time_s - accel_time - cruise_time
            along = accel_distance + cruise_distance + peak_speed*tau - 0.5*max_acceleration*tau**2
            speed = max(0.0, peak_speed - max_acceleration*tau)
            accel = -max_acceleration
        along = min(distance, max(0.0, along))
        position = tuple(start[i] + direction[i] * along for i in range(3))
        velocity = tuple(direction[i] * speed for i in range(3))
        acceleration = tuple(direction[i] * accel for i in range(3))
        if time_s == total_time:
            position, velocity = end, (0.0, 0.0, 0.0)
        samples.append(TrajectorySample(time_s, position, velocity, acceleration))
    return samples


def generate_path_trajectory(waypoints, max_speed, max_acceleration,
                             sample_period=0.02):
    """Concatenate rest-to-rest segments, retaining one copy of each junction."""
    points = [tuple(point) for point in waypoints]
    if not points:
        raise ValueError("at least one waypoint is required")
    if any(len(point) != 3 for point in points):
        raise ValueError("all waypoints must be 3-D")
    if len(points) == 1:
        zero = (0.0, 0.0, 0.0)
        return [TrajectorySample(0.0, tuple(float(v) for v in points[0]),
                                 zero, zero)]
    result = []
    elapsed = 0.0
    for start, end in zip(points, points[1:]):
        segment = generate_segment_trajectory(
            start, end, max_speed, max_acceleration, sample_period)
        for sample in (segment if not result else segment[1:]):
            result.append(TrajectorySample(
                elapsed + sample.time_s, sample.position,
                sample.velocity, sample.acceleration))
        elapsed = result[-1].time_s
    return result
