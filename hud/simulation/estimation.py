"""Lightweight attitude estimation algorithms for classroom experiments."""
import math


def wrap_pi(angle):
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


class ComplementaryAttitudeFilter:
    """Estimate roll/pitch by blending gyro integration with accelerometer tilt.

    This educational filter assumes accelerometer measurements are dominated
    by gravity during correction. It does not estimate yaw without a magnetometer.
    """

    def __init__(self, time_constant=0.5, initial_rpy=(0.0, 0.0, 0.0)):
        if not math.isfinite(time_constant) or time_constant <= 0.0:
            raise ValueError("time_constant must be positive and finite")
        self.time_constant = float(time_constant)
        self.roll, self.pitch, self.yaw = (float(v) for v in initial_rpy)

    def update(self, gyro_rad_s, accel_m_s2, dt):
        if not math.isfinite(dt) or dt <= 0.0 or dt > 0.1:
            raise ValueError("dt must be finite and in (0, 0.1] seconds")
        if len(gyro_rad_s) != 3 or len(accel_m_s2) != 3:
            raise ValueError("gyro and accelerometer samples must have 3 axes")
        gx, gy, gz = (float(v) for v in gyro_rad_s)
        ax, ay, az = (float(v) for v in accel_m_s2)
        if not all(math.isfinite(v) for v in (gx, gy, gz, ax, ay, az)):
            raise ValueError("sensor samples must be finite")

        self.roll += gx * dt
        self.pitch += gy * dt
        self.yaw = wrap_pi(self.yaw + gz * dt)

        magnitude = math.sqrt(ax * ax + ay * ay + az * az)
        if magnitude > 1e-6:
            accel_roll = math.atan2(ay, az)
            accel_pitch = math.atan2(-ax, math.sqrt(ay * ay + az * az))
            alpha = self.time_constant / (self.time_constant + dt)
            self.roll = alpha * self.roll + (1.0 - alpha) * accel_roll
            self.pitch = alpha * self.pitch + (1.0 - alpha) * accel_pitch

        self.roll = wrap_pi(self.roll)
        self.pitch = wrap_pi(self.pitch)
        return self.roll, self.pitch, self.yaw
