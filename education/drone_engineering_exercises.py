"""Reference answers for first-principles drone engineering exercises.

All functions are pure Python so they can be studied without a flight stack.
They are educational primitives, not certified flight-control software.
"""

import math


def vector_norm(vector):
    return math.sqrt(sum(float(v) ** 2 for v in vector))


def normalize_vector(vector):
    magnitude = vector_norm(vector)
    if magnitude <= 1e-12:
        raise ValueError("cannot normalize a zero-length vector")
    return tuple(float(v) / magnitude for v in vector)


def euler_to_quaternion(roll, pitch, yaw):
    """Return normalized (w, x, y, z) quaternion for ZYX yaw-pitch-roll."""
    cr, sr = math.cos(roll / 2), math.sin(roll / 2)
    cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
    cy, sy = math.cos(yaw / 2), math.sin(yaw / 2)
    q = (
        cy * cp * cr + sy * sp * sr,
        cy * cp * sr - sy * sp * cr,
        cy * sp * cr + sy * cp * sr,
        sy * cp * cr - cy * sp * sr,
    )
    magnitude = vector_norm(q)
    return tuple(v / magnitude for v in q)


def quaternion_multiply(a, b):
    """Hamilton product of (w, x, y, z) quaternions."""
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def quaternion_rotate(q, vector):
    """Rotate a 3-vector by a unit quaternion."""
    w, x, y, z = normalize_vector(q)
    vx, vy, vz = vector
    # Equivalent to q * (0,v) * conjugate(q), expanded for efficiency.
    tx, ty, tz = 2 * (y * vz - z * vy), 2 * (z * vx - x * vz), 2 * (x * vy - y * vx)
    return (
        vx + w * tx + y * tz - z * ty,
        vy + w * ty + z * tx - x * tz,
        vz + w * tz + x * ty - y * tx,
    )


def rotation_matrix_zyx(roll, pitch, yaw):
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    return (
        (cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr),
        (sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr),
        (-sp, cp * sr, cp * cr),
    )


def matrix_rotate(matrix, vector):
    return tuple(sum(matrix[i][j] * vector[j] for j in range(3)) for i in range(3))


def rotor_thrust(thrust_coefficient, angular_speed):
    if thrust_coefficient < 0 or angular_speed < 0:
        raise ValueError("thrust coefficient and rotor speed must be non-negative")
    return thrust_coefficient * angular_speed**2


def hover_rotor_speed(mass, gravity, thrust_coefficient, rotor_count=4):
    if mass <= 0 or gravity <= 0 or thrust_coefficient <= 0 or rotor_count <= 0:
        raise ValueError("mass, gravity, coefficient and rotor count must be positive")
    return math.sqrt(mass * gravity / (rotor_count * thrust_coefficient))


def motor_first_order_step(current_speed, target_speed, dt, time_constant):
    if dt <= 0 or time_constant <= 0:
        raise ValueError("dt and time constant must be positive")
    return current_speed + (target_speed - current_speed) * (
        1.0 - math.exp(-dt / time_constant)
    )


def pid_step(
    error, integral, previous_error, dt, kp, ki, kd, integral_limit=float("inf")
):
    if dt <= 0:
        raise ValueError("dt must be positive")
    candidate = max(-integral_limit, min(integral_limit, integral + error * dt))
    derivative = (error - previous_error) / dt
    output = kp * error + ki * candidate + kd * derivative
    return output, candidate


def wrap_angle(angle):
    return (angle + math.pi) % (2 * math.pi) - math.pi


def complementary_angle_step(estimate, gyro_rate, reference_angle, dt, time_constant):
    if dt <= 0 or time_constant <= 0:
        raise ValueError("dt and time constant must be positive")
    predicted = wrap_angle(estimate + gyro_rate * dt)
    alpha = time_constant / (time_constant + dt)
    innovation = wrap_angle(reference_angle - predicted)
    return wrap_angle(predicted + (1 - alpha) * innovation)


def distance_3d(a, b):
    return math.sqrt(sum((float(a[i]) - float(b[i])) ** 2 for i in range(3)))


def waypoint_velocity_command(position, velocity, target, kp, kd, max_speed):
    if max_speed < 0:
        raise ValueError("max_speed must be non-negative")
    command = [kp * (target[i] - position[i]) - kd * velocity[i] for i in range(3)]
    magnitude = vector_norm(command)
    if magnitude > max_speed and magnitude > 0:
        command = [v * max_speed / magnitude for v in command]
    return tuple(command)


def battery_power(voltage, current):
    if voltage < 0 or current < 0:
        raise ValueError("voltage and current must be non-negative")
    return voltage * current


def remaining_flight_time_seconds(
    remaining_capacity_ah, current_a, reserve_fraction=0.2
):
    if remaining_capacity_ah < 0 or current_a <= 0 or not 0 <= reserve_fraction < 1:
        raise ValueError("invalid capacity, current, or reserve")
    usable = remaining_capacity_ah * (1 - reserve_fraction)
    return usable / current_a * 3600


def inside_cylindrical_geofence(
    position, center_xy, radius, min_altitude, max_altitude
):
    if radius <= 0 or min_altitude > max_altitude:
        raise ValueError("invalid geofence bounds")
    horizontal = math.hypot(position[0] - center_xy[0], position[1] - center_xy[1])
    return horizontal <= radius and min_altitude <= position[2] <= max_altitude


def minimum_turn_radius(speed, max_lateral_acceleration):
    if speed < 0 or max_lateral_acceleration <= 0:
        raise ValueError("speed must be non-negative and acceleration positive")
    return speed**2 / max_lateral_acceleration


def link_margin_db(received_power_dbm, receiver_sensitivity_dbm):
    return received_power_dbm - receiver_sensitivity_dbm
