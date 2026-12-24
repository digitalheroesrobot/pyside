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


def generate_segment_trajectory(
    start, end, max_speed, max_acceleration, sample_period=0.02
):
    """Generate a straight-line rest-to-rest segment with bounded speed/accel."""
    start, end = tuple(float(v) for v in start), tuple(float(v) for v in end)
    if len(start) != 3 or len(end) != 3:
        raise ValueError("segment endpoints must be 3-D")
    if not all(math.isfinite(v) for v in start + end):
        raise ValueError("segment endpoints must be finite")
    if (
        not math.isfinite(max_speed)
        or not math.isfinite(max_acceleration)
        or not math.isfinite(sample_period)
        or max_speed <= 0
        or max_acceleration <= 0
        or sample_period <= 0
    ):
        raise ValueError("speed, acceleration and sample period must be positive")
    delta = tuple(end[i] - start[i] for i in range(3))
    distance = math.sqrt(sum(v * v for v in delta))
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
    times = [min(i * sample_period, total_time) for i in range(sample_count + 1)]
    if times[-1] != total_time:
        times.append(total_time)

    samples = []
    accel_distance = 0.5 * max_acceleration * accel_time**2
    cruise_distance = peak_speed * cruise_time
    for time_s in times:
        if time_s <= accel_time:
            along = 0.5 * max_acceleration * time_s**2
            speed = max_acceleration * time_s
            accel = max_acceleration
        elif time_s <= accel_time + cruise_time:
            tau = time_s - accel_time
            along = accel_distance + peak_speed * tau
            speed = peak_speed
            accel = 0.0
        else:
            tau = time_s - accel_time - cruise_time
            along = (
                accel_distance
                + cruise_distance
                + peak_speed * tau
                - 0.5 * max_acceleration * tau**2
            )
            speed = max(0.0, peak_speed - max_acceleration * tau)
            accel = -max_acceleration
        along = min(distance, max(0.0, along))
        position = tuple(start[i] + direction[i] * along for i in range(3))
        velocity = tuple(direction[i] * speed for i in range(3))
        acceleration = tuple(direction[i] * accel for i in range(3))
        if time_s == total_time:
            position, velocity = end, (0.0, 0.0, 0.0)
        samples.append(TrajectorySample(time_s, position, velocity, acceleration))
    return samples


def generate_path_trajectory(
    waypoints, max_speed, max_acceleration, sample_period=0.02
):
    """Concatenate rest-to-rest segments, retaining one copy of each junction."""
    points = [tuple(point) for point in waypoints]
    if not points:
        raise ValueError("at least one waypoint is required")
    if any(len(point) != 3 for point in points):
        raise ValueError("all waypoints must be 3-D")
    if len(points) == 1:
        zero = (0.0, 0.0, 0.0)
        return [TrajectorySample(0.0, tuple(float(v) for v in points[0]), zero, zero)]
    result = []
    elapsed = 0.0
    for start, end in zip(points, points[1:]):
        segment = generate_segment_trajectory(
            start, end, max_speed, max_acceleration, sample_period
        )
        for sample in segment if not result else segment[1:]:
            result.append(
                TrajectorySample(
                    elapsed + sample.time_s,
                    sample.position,
                    sample.velocity,
                    sample.acceleration,
                )
            )
        elapsed = result[-1].time_s
    return result


def generate_scurve_segment(
    start, end, max_speed, max_acceleration, max_jerk, sample_period=0.01
):
    """Generate a symmetric seven-phase jerk-limited rest-to-rest segment.

    The scalar profile is projected along a straight 3-D line. It limits speed,
    acceleration and jerk, but does not enforce vehicle attitude, motor,
    obstacle-clearance or coupled multi-axis constraints.
    """
    start = tuple(float(v) for v in start)
    end = tuple(float(v) for v in end)
    limits = (max_speed, max_acceleration, max_jerk, sample_period)
    if (
        len(start) != 3
        or len(end) != 3
        or not all(math.isfinite(v) for v in start + end)
    ):
        raise ValueError("endpoints must be finite 3-D vectors")
    if not all(math.isfinite(v) and v > 0 for v in limits):
        raise ValueError("speed, acceleration, jerk and sample period must be positive")
    delta = tuple(end[i] - start[i] for i in range(3))
    distance = math.sqrt(sum(v * v for v in delta))
    zero = (0.0, 0.0, 0.0)
    if distance <= 1e-12:
        return [TrajectorySample(0.0, start, zero, zero)]
    direction = tuple(v / distance for v in delta)

    def accel_profile(peak):
        tj_limit = max_acceleration / max_jerk
        tj = min(math.sqrt(peak / max_jerk), tj_limit)
        ta = max(0.0, peak / max_acceleration - tj)
        phases = ((max_jerk, tj), (0.0, ta), (-max_jerk, tj))
        x = v = a = 0.0
        for jerk, duration in phases:
            x += v * duration + 0.5 * a * duration**2 + jerk * duration**3 / 6
            v += a * duration + 0.5 * jerk * duration**2
            a += jerk * duration
        return x, phases

    accel_distance, phases = accel_profile(max_speed)
    if 2.0 * accel_distance <= distance:
        peak = max_speed
    else:
        low, high = 0.0, max_speed
        for _ in range(80):
            mid = 0.5 * (low + high)
            d, _ = accel_profile(mid)
            if 2.0 * d > distance:
                high = mid
            else:
                low = mid
        peak = 0.5 * (low + high)
        accel_distance, phases = accel_profile(peak)
    cruise_time = max(0.0, (distance - 2.0 * accel_distance) / peak)
    all_phases = list(phases) + [(0.0, cruise_time)] + [(j, d) for j, d in phases[::-1]]
    total_time = sum(duration for _, duration in all_phases)
    times = [i * sample_period for i in range(int(total_time / sample_period) + 1)]
    if not times or times[-1] < total_time - 1e-12:
        times.append(total_time)
    samples = []
    for time_s in times:
        remaining = time_s
        x = v = a = 0.0
        for jerk, duration in all_phases:
            step = min(remaining, duration)
            x += v * step + 0.5 * a * step**2 + jerk * step**3 / 6
            v += a * step + 0.5 * jerk * step**2
            a += jerk * step
            remaining -= step
            if remaining <= 1e-12:
                break
        x = min(distance, max(0.0, x))
        pos = tuple(start[i] + direction[i] * x for i in range(3))
        vel = tuple(direction[i] * max(0.0, v) for i in range(3))
        acc = tuple(direction[i] * a for i in range(3))
        if time_s >= total_time - 1e-12:
            pos, vel, acc = end, zero, zero
        samples.append(TrajectorySample(time_s, pos, vel, acc))
    return samples
