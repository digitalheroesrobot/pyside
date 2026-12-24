"""Guarded waypoint mission state machine for simulation and teaching.

The executor selects position targets and evaluates safety guards. It does not
generate a dynamically feasible trajectory or send commands to a vehicle.
"""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class MissionStatus:
    state: str
    waypoint_index: int
    target: tuple
    message: str


class MissionExecutor:
    STATES = {
        "IDLE",
        "ACTIVE",
        "PAUSED",
        "HOLD",
        "RETURN_HOME",
        "LANDING",
        "COMPLETE",
        "ABORTED",
    }

    def __init__(
        self,
        waypoints,
        home=(0.0, 0.0, 0.0),
        acceptance_radius=0.5,
        max_arrival_speed=0.35,
        geofence_radius=100.0,
        min_altitude=0.0,
        max_altitude=120.0,
        low_battery_threshold=0.2,
    ):
        self.waypoints = [self._point(point) for point in waypoints]
        if not self.waypoints:
            raise ValueError("mission requires at least one waypoint")
        self.home = self._point(home)
        limits = (
            acceptance_radius,
            max_arrival_speed,
            geofence_radius,
            low_battery_threshold,
        )
        if any(not math.isfinite(v) for v in limits):
            raise ValueError("mission limits must be finite")
        if acceptance_radius <= 0 or max_arrival_speed < 0 or geofence_radius <= 0:
            raise ValueError("invalid mission geometry or arrival speed")
        if (
            not math.isfinite(min_altitude)
            or not math.isfinite(max_altitude)
            or min_altitude > max_altitude
            or not 0 <= low_battery_threshold < 1
        ):
            raise ValueError("invalid altitude or battery limits")
        self.acceptance_radius = acceptance_radius
        self.max_arrival_speed = max_arrival_speed
        self.geofence_radius = geofence_radius
        self.min_altitude = min_altitude
        self.max_altitude = max_altitude
        self.low_battery_threshold = low_battery_threshold
        self.state = "IDLE"
        self.index = 0
        self.message = "Mission not started"

    @staticmethod
    def _point(point):
        if len(point) != 3:
            raise ValueError("waypoints must contain x, y, z")
        result = tuple(float(v) for v in point)
        if not all(math.isfinite(v) for v in result):
            raise ValueError("waypoints must be finite")
        return result

    def start(self):
        if self.state not in ("IDLE", "PAUSED"):
            raise RuntimeError("mission can only start or resume from IDLE/PAUSED")
        self.state = "ACTIVE"
        self.message = "Mission active"

    def pause(self):
        if self.state != "ACTIVE":
            raise RuntimeError("only an active mission can be paused")
        self.state = "PAUSED"
        self.message = "Mission paused"

    def resume(self):
        if self.state not in ("PAUSED", "HOLD"):
            raise RuntimeError("only a paused or held mission can be resumed")
        self.state = "ACTIVE"
        self.message = "Mission resumed by operator"

    def abort(self, reason="Operator abort"):
        if self.state in ("COMPLETE", "ABORTED"):
            return
        self.state = "ABORTED"
        self.message = str(reason)

    def request_return_home(self, reason="Return-to-home requested"):
        if self.state not in ("COMPLETE", "ABORTED"):
            self.state = "RETURN_HOME"
            self.message = str(reason)

    def _inside_geofence(self, position):
        return (
            math.hypot(position[0] - self.home[0], position[1] - self.home[1])
            <= self.geofence_radius
            and self.min_altitude <= position[2] <= self.max_altitude
        )

    def update(
        self, position, velocity, battery_fraction=1.0, link_ok=True, gnss_ok=True
    ):
        position = self._point(position)
        velocity = self._point(velocity)
        if not math.isfinite(battery_fraction) or not 0 <= battery_fraction <= 1:
            raise ValueError("battery fraction must be in [0, 1]")

        if self.state in ("IDLE", "PAUSED", "COMPLETE", "ABORTED"):
            target = (
                self.home
                if self.state == "COMPLETE"
                else (
                    self.waypoints[self.index]
                    if self.state in ("IDLE", "PAUSED")
                    else position
                )
            )
            return MissionStatus(self.state, self.index, target, self.message)

        if not gnss_ok:
            self.state = "HOLD"
            self.message = "GNSS degraded: hold position pending operator action"
        elif not link_ok:
            self.request_return_home("Link lost: return-to-home")
        elif battery_fraction <= self.low_battery_threshold:
            self.request_return_home("Low battery: return-to-home")
        elif not self._inside_geofence(position):
            self.request_return_home("Geofence breach: return-to-home")

        if self.state == "HOLD":
            return MissionStatus(self.state, self.index, position, self.message)

        if self.state == "ACTIVE":
            target = self.waypoints[self.index]
            distance = math.dist(position, target)
            speed = math.sqrt(sum(v * v for v in velocity))
            if distance <= self.acceptance_radius and speed <= self.max_arrival_speed:
                self.index += 1
                if self.index >= len(self.waypoints):
                    self.request_return_home("Mission complete: returning home")
                    target = self.home
                else:
                    target = self.waypoints[self.index]
            else:
                target = self.waypoints[self.index]
        elif self.state == "RETURN_HOME":
            target = self.home
            if (
                math.hypot(position[0] - self.home[0], position[1] - self.home[1])
                <= self.acceptance_radius
                and math.hypot(velocity[0], velocity[1]) <= self.max_arrival_speed
            ):
                self.state = "LANDING"
                self.message = "Home reached: landing required"
        else:
            target = position
        return MissionStatus(self.state, self.index, target, self.message)

    def confirm_landed(self, altitude, vertical_speed):
        if self.state != "LANDING":
            raise RuntimeError("landing confirmation is only valid in LANDING")
        altitude, vertical_speed = float(altitude), float(vertical_speed)
        if not math.isfinite(altitude) or not math.isfinite(vertical_speed):
            raise ValueError("landing measurements must be finite")
        if abs(altitude) > 0.08 or abs(vertical_speed) > 0.12:
            return False
        self.state = "COMPLETE"
        self.message = "Mission safely completed"
        return True
