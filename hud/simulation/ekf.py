"""15-state error-state EKF for educational inertial/GNSS/barometer fusion.

Nominal state: ENU position and velocity, world-from-body quaternion,
accelerometer bias and gyro bias. Error ordering is [dp,dv,dtheta,dba,dbg].
Quaternion order is (w,x,y,z). This is a classroom implementation, not a
validated flight-navigation estimator.
"""

import math


def _vnorm(v):
    return math.sqrt(sum(x * x for x in v))


def _qnormalize(q):
    n = _vnorm(q)
    if n < 1e-12:
        raise ValueError("invalid quaternion")
    return tuple(x / n for x in q)


def _qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def _rotation(q):
    w, x, y, z = q
    return (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    )


def _mat_vec(a, v):
    return [sum(row[j] * v[j] for j in range(len(v))) for row in a]


def _transpose(a):
    return [list(row) for row in zip(*a)]


def _matmul(a, b):
    bt = _transpose(b)
    return [[sum(x * y for x, y in zip(row, col)) for col in bt] for row in a]


def _skew(v):
    x, y, z = v
    return [[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]]


class ErrorStateEKF:
    """15-state error-state EKF with sequential scalar measurement updates."""

    DIM = 15

    def __init__(
        self,
        gravity=9.80665,
        initial_position=(0, 0, 0),
        initial_velocity=(0, 0, 0),
        initial_quaternion=(1, 0, 0, 0),
        accel_noise=0.12,
        gyro_noise=0.015,
        accel_bias_walk=0.002,
        gyro_bias_walk=0.0002,
        initial_position_std=3.0,
        initial_velocity_std=1.0,
        initial_attitude_std=0.25,
        initial_accel_bias_std=0.2,
        initial_gyro_bias_std=0.03,
    ):
        values = (
            gravity,
            accel_noise,
            gyro_noise,
            accel_bias_walk,
            gyro_bias_walk,
            initial_position_std,
            initial_velocity_std,
            initial_attitude_std,
            initial_accel_bias_std,
            initial_gyro_bias_std,
        )
        if (
            not all(math.isfinite(v) for v in values)
            or gravity <= 0
            or any(v < 0 for v in values[1:])
        ):
            raise ValueError(
                "EKF parameters must be finite and non-negative; gravity positive"
            )
        self.gravity = float(gravity)
        self.position = [float(v) for v in initial_position]
        self.velocity = [float(v) for v in initial_velocity]
        if (
            len(self.position) != 3
            or len(self.velocity) != 3
            or not all(math.isfinite(v) for v in self.position + self.velocity)
        ):
            raise ValueError("initial position and velocity must be finite 3-vectors")
        quaternion = tuple(float(v) for v in initial_quaternion)
        if len(quaternion) != 4 or not all(math.isfinite(v) for v in quaternion):
            raise ValueError("initial quaternion must contain four finite values")
        self.quaternion = _qnormalize(quaternion)
        self.accel_bias = [0.0] * 3
        self.gyro_bias = [0.0] * 3
        self.accel_noise = float(accel_noise)
        self.gyro_noise = float(gyro_noise)
        self.accel_bias_walk = float(accel_bias_walk)
        self.gyro_bias_walk = float(gyro_bias_walk)
        std = (
            [initial_position_std] * 3
            + [initial_velocity_std] * 3
            + [initial_attitude_std] * 3
            + [initial_accel_bias_std] * 3
            + [initial_gyro_bias_std] * 3
        )
        self.P = [[0.0] * 15 for _ in range(15)]
        for i, s in enumerate(std):
            self.P[i][i] = s * s
        self.last_acceleration_enu = (0.0, 0.0, 0.0)

    def euler(self):
        w, x, y, z = self.quaternion
        roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
        sinp = 2 * (w * y - z * x)
        pitch = math.copysign(math.pi / 2, sinp) if abs(sinp) >= 1 else math.asin(sinp)
        yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
        return roll, pitch, yaw

    def _inject_attitude_error(self, dtheta):
        angle = _vnorm(dtheta)
        if angle > 1e-12:
            half = 0.5 * angle
            dq = (math.cos(half), *(math.sin(half) * v / angle for v in dtheta))
            # Right-multiplication keeps the error angle in body coordinates,
            # matching F_theta=-skew(gyro) and F_v_theta=-R*skew(f).
            self.quaternion = _qnormalize(_qmul(self.quaternion, dq))

    def _scalar_update(self, h, residual, variance):
        if not math.isfinite(residual) or not math.isfinite(variance) or variance <= 0:
            raise ValueError(
                "measurement residual and variance must be finite; variance positive"
            )
        ph = [sum(self.P[i][j] * h[j] for j in range(15)) for i in range(15)]
        innovation = variance + sum(h[i] * ph[i] for i in range(15))
        if innovation <= 1e-15:
            return
        k = [v / innovation for v in ph]
        dx = [v * residual for v in k]
        self.position = [self.position[i] + dx[i] for i in range(3)]
        self.velocity = [self.velocity[i] + dx[3 + i] for i in range(3)]
        self._inject_attitude_error(dx[6:9])
        self.accel_bias = [self.accel_bias[i] + dx[9 + i] for i in range(3)]
        self.gyro_bias = [self.gyro_bias[i] + dx[12 + i] for i in range(3)]
        # The scalar Joseph update is algebraically equivalent to
        # P_new = P - (P H^T)(H P) / S. Using this rank-one form avoids
        # allocating and multiplying three 15x15 matrices for every sensor
        # axis while retaining the same scalar Kalman covariance update.
        inverse_innovation = 1.0 / innovation
        for i in range(self.DIM):
            for j in range(i, self.DIM):
                updated = self.P[i][j] - ph[i] * ph[j] * inverse_innovation
                self.P[i][j] = updated
                self.P[j][i] = updated

    def _update_vector(self, offset, measurement, variance):
        if len(measurement) != 3 or not all(
            math.isfinite(float(v)) for v in measurement
        ):
            raise ValueError("measurement must be a finite 3-vector")
        state = self.position if offset == 0 else self.velocity
        for axis in range(3):
            h = [0.0] * 15
            h[offset + axis] = 1.0
            self._scalar_update(h, float(measurement[axis]) - state[axis], variance)

    def propagate(self, gyro_rad_s, accel_m_s2, dt):
        if not math.isfinite(dt) or dt <= 0 or dt > 0.05:
            raise ValueError("dt must be finite and in (0, 0.05]")
        if len(gyro_rad_s) != 3 or len(accel_m_s2) != 3:
            raise ValueError("IMU samples must have three axes")
        gyro = [float(gyro_rad_s[i]) - self.gyro_bias[i] for i in range(3)]
        specific = [float(accel_m_s2[i]) - self.accel_bias[i] for i in range(3)]
        if not all(math.isfinite(v) for v in gyro + specific):
            raise ValueError("IMU samples must be finite")
        angle = _vnorm(gyro) * dt
        if angle > 1e-12:
            half = 0.5 * angle
            dq = (math.cos(half), *(math.sin(half) * v / _vnorm(gyro) for v in gyro))
            self.quaternion = _qnormalize(_qmul(self.quaternion, dq))
        r = _rotation(self.quaternion)
        acc = _mat_vec(r, specific)
        acc[2] -= self.gravity
        self.last_acceleration_enu = tuple(acc)
        for i in range(3):
            self.position[i] += self.velocity[i] * dt + 0.5 * acc[i] * dt * dt
            self.velocity[i] += acc[i] * dt
        f = [[float(i == j) for j in range(15)] for i in range(15)]
        for i in range(3):
            f[i][3 + i] = dt
        rsk = _matmul(r, _skew(specific))
        for i in range(3):
            for j in range(3):
                f[3 + i][6 + j] = -rsk[i][j] * dt
                f[3 + i][9 + j] = -r[i][j] * dt
        wsk = _skew(gyro)
        for i in range(3):
            for j in range(3):
                f[6 + i][6 + j] -= wsk[i][j] * dt
            f[6 + i][12 + i] = -dt
        fp = _matmul(f, self.P)
        self.P = _matmul(fp, _transpose(f))
        qdiag = (
            [self.accel_noise**2 * dt**3 / 3] * 3
            + [self.accel_noise**2 * dt] * 3
            + [self.gyro_noise**2 * dt] * 3
            + [self.accel_bias_walk**2 * dt] * 3
            + [self.gyro_bias_walk**2 * dt] * 3
        )
        for i, q in enumerate(qdiag):
            self.P[i][i] += q
        # Correlated position/velocity process noise from integrated white
        # acceleration noise (per ENU axis).
        for i in range(3):
            cross = self.accel_noise**2 * dt**2 / 2.0
            self.P[i][3 + i] += cross
            self.P[3 + i][i] += cross

    def update_gnss(
        self, position_enu, velocity_enu, position_std=1.2, velocity_std=0.08
    ):
        if position_std <= 0 or velocity_std <= 0:
            raise ValueError("GNSS standard deviations must be positive")
        self._update_vector(0, position_enu, position_std**2)
        self._update_vector(3, velocity_enu, velocity_std**2)

    def update_barometer(self, altitude_m, altitude_std=0.2):
        if (
            not math.isfinite(altitude_m)
            or not math.isfinite(altitude_std)
            or altitude_std <= 0
        ):
            raise ValueError(
                "barometer measurement and standard deviation must be valid"
            )
        h = [0.0] * 15
        h[2] = 1.0
        self._scalar_update(h, float(altitude_m) - self.position[2], altitude_std**2)

    def update_magnetometer(self, field_body, declination_rad=0.0, heading_std=0.12):
        if len(field_body) != 3 or not all(math.isfinite(float(v)) for v in field_body):
            raise ValueError("magnetometer must be a finite 3-vector")
        if (
            not math.isfinite(declination_rad)
            or not math.isfinite(heading_std)
            or heading_std <= 0
        ):
            raise ValueError("magnetic reference and heading uncertainty must be valid")
        roll, pitch, yaw = self.euler()
        mx, my, mz = (float(v) for v in field_body)
        sr, cr = math.sin(roll), math.cos(roll)
        sp, cp = math.sin(pitch), math.cos(pitch)
        hx = cp * mx + sp * sr * my - sp * cr * mz
        hy = cr * my + sr * mz
        if math.hypot(hx, hy) < 1e-8:
            return
        measured = math.atan2(-hy, hx) + declination_rad
        residual = (measured - yaw + math.pi) % (2 * math.pi) - math.pi
        h = [0.0] * 15
        h[8] = 1.0
        self._scalar_update(h, residual, heading_std**2)

    def snapshot(self):
        return {
            "position_enu_m": tuple(self.position),
            "velocity_enu_m_s": tuple(self.velocity),
            "euler_rad": self.euler(),
            "quaternion_wxyz": tuple(self.quaternion),
            "accel_bias_m_s2": tuple(self.accel_bias),
            "gyro_bias_rad_s": tuple(self.gyro_bias),
            "position_std_m": tuple(
                math.sqrt(max(0.0, self.P[i][i])) for i in range(3)
            ),
            "velocity_std_m_s": tuple(
                math.sqrt(max(0.0, self.P[3 + i][3 + i])) for i in range(3)
            ),
            "attitude_std_rad": tuple(
                math.sqrt(max(0.0, self.P[6 + i][6 + i])) for i in range(3)
            ),
        }
