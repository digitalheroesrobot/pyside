"""Lightweight attitude estimation algorithms for classroom experiments."""

import math


def wrap_pi(angle):
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


class ComplementaryAttitudeFilter:
    """Gyro propagation with gravity roll/pitch and optional magnetic yaw correction.

    Accelerometer correction assumes specific force is gravity-dominated. The
    magnetometer path uses a tilt-compensated horizontal field projection and
    assumes a calibrated, locally undisturbed magnetic reference. This is not
    an EKF and does not estimate position, velocity, or sensor biases.
    """

    def __init__(
        self,
        time_constant=0.5,
        initial_rpy=(0.0, 0.0, 0.0),
        magnetic_declination_rad=0.0,
    ):
        if not math.isfinite(time_constant) or time_constant <= 0.0:
            raise ValueError("time_constant must be positive and finite")
        if not math.isfinite(magnetic_declination_rad):
            raise ValueError("magnetic declination must be finite")
        self.time_constant = float(time_constant)
        self.magnetic_declination = float(magnetic_declination_rad)
        self.roll, self.pitch, self.yaw = (float(v) for v in initial_rpy)

    def update(self, gyro_rad_s, accel_m_s2, dt, magnetometer_body=None):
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

        alpha = self.time_constant / (self.time_constant + dt)
        magnitude = math.sqrt(ax * ax + ay * ay + az * az)
        if magnitude > 1e-6:
            accel_roll = math.atan2(ay, az)
            accel_pitch = math.atan2(-ax, math.sqrt(ay * ay + az * az))
            self.roll = wrap_pi(
                self.roll + (1.0 - alpha) * wrap_pi(accel_roll - self.roll)
            )
            self.pitch = wrap_pi(
                self.pitch + (1.0 - alpha) * wrap_pi(accel_pitch - self.pitch)
            )

        if magnetometer_body is not None:
            if len(magnetometer_body) != 3:
                raise ValueError("magnetometer sample must have 3 axes")
            mx, my, mz = (float(v) for v in magnetometer_body)
            if not all(math.isfinite(v) for v in (mx, my, mz)):
                raise ValueError("magnetometer samples must be finite")
            sr, cr = math.sin(self.roll), math.cos(self.roll)
            sp, cp = math.sin(self.pitch), math.cos(self.pitch)
            # Rotate the measured field into a leveled body frame.
            horizontal_x = cp * mx + sp * sr * my - sp * cr * mz
            horizontal_y = cr * my + sr * mz
            if math.hypot(horizontal_x, horizontal_y) > 1e-8:
                magnetic_yaw = wrap_pi(
                    self.magnetic_declination - math.atan2(horizontal_y, horizontal_x)
                )
                self.yaw = wrap_pi(
                    self.yaw + (1.0 - alpha) * wrap_pi(magnetic_yaw - self.yaw)
                )

        return self.roll, self.pitch, self.yaw
