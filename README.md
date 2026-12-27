# AEROS HUD — Reusable PySide6 Control Pages

A reusable dark aerospace HUD component library. The application demonstrates three independent, embeddable operator pages inspired by the supplied references.

## Three independent pages

1. **Drone Command** — 3D quad-rotor model, telemetry, attitude, battery, and command controls.
2. **Mission & Navigation** — tactical route display, waypoints, mission metrics, and mission status.
3. **Pilot & Environment** — animated radar sweep, artificial horizon, environmental readings, system health, and alerts.

Each page is a standalone `QWidget` subclass. Embed only the page you need in any PySide6 application; no main-window inheritance or shared application state is required.

```python
from PySide6.QtWidgets import QApplication, QMainWindow
from hud.pages.drone_command import DroneCommandPage

app = QApplication([])
window = QMainWindow()
window.setCentralWidget(DroneCommandPage())
window.resize(1500, 900)
window.show()
app.exec()
```

Use `MissionNavigationPage` from `hud.pages.mission_navigation` or `PilotEnvironmentPage` from `hud.pages.pilot_environment` in the same way. Copy the `hud/` package and install `requirements.txt` to reuse a page in another project.

## Local 3D drone asset

The Drone Command viewport uses the local GLB assets in `models/drone/glb/`. The viewer loads these assets through the embedded Three.js viewer; no external model download is required. Keep the repository's `models/` directory when reusing the application.


## Run

Python 3.10+ recommended.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

## Package structure

```text
app.py
hud/
  __init__.py
  theme.py
  components.py
  pages/
    __init__.py
    drone_command.py
    mission_navigation.py
    pilot_environment.py
requirements.txt
```

## Hardware and data safety

This repository is a visual UI prototype. Telemetry, radar contacts, environmental readings, and all flight commands are simulated. No autopilot, radio, network control protocol, or physical drone is connected. Integrate real systems only through separately tested adapters, with independent command authorization, geofencing, failsafes, and hardware-in-the-loop validation.

## Reusable widget components

Shared visual primitives live in `hud/widgets/` and can be embedded independently:

- `HudPanel` — consistent titled panel with a public `content_layout`.
- `MetricTile` — compact live metric; update through `value_label`.
- `StatusRow` — semantic status row with `set_state()`.
- `EyebrowLabel` and `ValueLabel` — consistent typography primitives.

Existing controls and data cards remain in `hud/components.py`:

- `HudButton`, `StatusPill`, `TelemetryCard`, and `Drone3DView`.

Example:

```python
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout
from hud.widgets import HudPanel, MetricTile, StatusRow

app = QApplication([])
page = QWidget()
layout = QVBoxLayout(page)

panel = HudPanel("Vehicle telemetry", "Live")
layout.addWidget(panel)

metric = MetricTile("Ground speed", "12.4", "m/s")
panel.content_layout.addWidget(metric)

status = StatusRow("GNSS receiver", "3D FIX", "good")
panel.content_layout.addWidget(status)

page.show()
app.exec()
```

The three page modules now consume the same `HudPanel` implementation, so panel styling and layout behavior can be maintained in one place. Drone Command also uses the shared metric, label, and status-row primitives.



## Teaching-grade quadrotor simulation

The Drone Command page now uses a Python rigid-body simulation rather than directly
moving the 3D model from joystick values. The simulation advances at a fixed 200 Hz;
the HUD and Three.js viewer consume the resulting state at the display update rate.

Core implementation:

- `hud/simulation/quadrotor.py` — state and parameter dataclasses, Quad-X motor
  allocation, first-order motor response, thrust generation, rigid-body rotational
  dynamics, gravity, linear drag, and ground contact.
- `hud/pages/drone_command.py` — maps pilot inputs to bounded attitude/yaw-rate
  commands and advances the physics engine.
- `hud/three/viewer.html` — renders the Python-computed position, attitude, velocity,
  and rotor speed; it does not generate flight motion when physics state is supplied.
- `tests/test_quadrotor_simulation.py` — regression tests for motor response, mixer
  force/torque reconstruction, Euler kinematics, ground contact, input validation,
  and deterministic sensor measurements.

- `hud/simulation/navigation.py` — occupancy-grid A*, diagonal corner-cutting
  prevention, and collision-checked path smoothing.
- `hud/simulation/flight_controller.py` — cascaded ENU position/altitude hold,
  bounded tilt references, yaw hold, and return-to-home state transition.
- `tests/test_navigation.py` — obstacle detours, unreachable goals, diagonal
  collision prevention, and path-smoothing clearance.
- `tests/test_flight_controller.py` — hover-throttle, bounded position correction,
  altitude response, RTL arrival, and timestep validation.

### Closed-loop flight modes

The Drone Command page uses the position controller for takeoff, hover/position
hold, landing, and return-to-home. The controller captures a home position when
the simulated vehicle is armed. Horizontal position error and velocity feedback
produce bounded ENU acceleration requests, which are rotated into the current
heading-aligned body frame and converted into roll/pitch references. Altitude
feedback requests vertical acceleration and compensates collective thrust for
the commanded tilt. RTL first returns to the captured horizontal home point,
then transitions to landing. Manual stick/key inputs remain direct attitude and
throttle commands; releasing them returns the vehicle to position hold.

### Model assumptions and equations

The world frame is ENU: +X east, +Y north, +Z up. The body frame uses +X forward,
+Y right, +Z up. Rotor thrust is approximated by
`T_i = k_f * omega_i^2`; motor speed follows a first-order response
`d(omega_i)/dt = (omega_command - omega_i) / tau_m`.

Translation uses
`m * dv/dt = R * [0, 0, sum(T_i)] - [0, 0, m*g] - c_v*v`.
Rotation uses the rigid-body equation
`I * domega/dt = tau - omega x (I*omega) - c_w*omega`.

This remains an educational simplified model. The sensor suite now includes configurable measurement noise, gyro/accelerometer bias random walks, and a synthetic magnetic field; it does not yet model vibration, pressure/temperature effects, or GNSS multipath. Aerodynamic limitations include the absence of blade-element aerodynamics, propeller inflow, and ground effect. Wind is represented by a simple ENU mean/gust/turbulence model and relative-airspeed drag, not CFD. The attitude loop is a basic PD teaching controller. The complementary filter supports optional tilt-compensated magnetic yaw correction, but is not a full navigation EKF; neither controller nor estimator is a certified autopilot. Parameters are illustrative and must be identified from a real airframe before any hardware work.


## First-principles drone engineering curriculum

The structured 36-lesson course, eight integrated projects, learning outcomes,
and assessment standard are in
[`docs/DRONE_ENGINEERING_CURRICULUM.md`](docs/DRONE_ENGINEERING_CURRICULUM.md).
The sequence covers mathematics and frames, attitude representations, rigid-body
dynamics, aerodynamics, propulsion, simulation, sensor physics, estimation,
control, 3-D navigation, mission autonomy, communications, energy, safety, and
verification. Students derive and test algorithms before comparing them with
turnkey libraries.

The pure-Python reference exercise set is in
[`education/drone_engineering_exercises.py`](education/drone_engineering_exercises.py),
with automated checks in `tests/test_drone_engineering_exercises.py`. It includes
vector and quaternion operations, frame rotations, rotor thrust and hover speed,
motor response, PID with integral clamping, complementary angle correction,
waypoint velocity limiting, battery endurance, geofence checks, turn radius,
and radio link margin.

### 3-D voxel route planning

`hud/simulation/navigation_3d.py` implements 26-connected A* over a finite voxel
map with Euclidean heuristic, conservative diagonal transition checks, and
collision-checked path smoothing. Tests are in
`tests/test_navigation_3d.py`. This is a geometric planner, not a dynamically feasible or continuously
collision-checked flight trajectory. The Mission & Navigation page now uses
an example voxel route with guarded mission execution and simulated position
control. The 2-D planner remains available in `hud/simulation/navigation.py`.

### Sensor realism update

`hud/simulation/sensors.py` now models deterministic gyro/accelerometer bias
random walks and a body-frame magnetometer measurement in addition to IMU,
barometer, and GNSS noise. Bias walk and measurement noise are configurable.
The app now runs a teaching-grade 15-state error-state EKF for inertial,
GNSS, barometer and magnetometer fusion. It is not a production-validated
navigation stack; delayed measurements, lever arms, full sensor calibration,
and fault-isolation logic remain outside the model.


### Attitude estimation update

`ComplementaryAttitudeFilter.update()` accepts an optional body-frame
magnetometer vector. When supplied, it applies tilt compensation and a wrapped
magnetic-heading correction to reduce gyro yaw drift. This assumes a calibrated
magnetometer and a locally valid magnetic reference; magnetic interference and
accelerometer linear-acceleration errors still require gating and validation.
The filter remains a complementary filter, not an EKF or a complete navigation
solution. Regression tests are in `tests/test_attitude_filter.py`.


### Guarded waypoint mission execution

`hud/simulation/mission.py` provides a simulation-only mission state machine
with guarded waypoint acceptance (position and speed), pause/resume, operator
abort, GNSS-degraded hold, low-battery/link-loss/geofence return-home requests,
and landing confirmation. It selects targets and reports state; it does not yet
generate dynamically feasible trajectories or connect to a vehicle. Tests are
in `tests/test_mission_executor.py`.


## Regression tests

Run the complete pure-Python physics, sensor, estimator, control, navigation,
mission and education regression suite from the repository root:

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
```

The same command is run automatically by
`.github/workflows/python-tests.yml` on pushes to `main` and pull requests.
The GUI itself still requires a local PySide6/WebEngine runtime and a manual
smoke test; a passing unit suite does not validate rendering or real aircraft.


### Environment and battery integration

`hud/simulation/environment.py` contains a seeded ENU wind model and a
coulomb-counting battery model with open-circuit voltage and internal-resistance
sag. The quadrotor physics uses air-relative velocity for linear aerodynamic
drag through `set_wind_velocity()`. Drone Command now derives its battery
percentage from simulated rotor-speed load plus an electronics-current
approximation; this powertrain model is illustrative, not calibrated hardware
telemetry. Tests are in `tests/test_environment_models.py`.


### Time-parameterized trajectory generation

`hud/simulation/trajectory.py` converts 3-D waypoint segments into sampled
rest-to-rest triangular or trapezoidal speed profiles with scalar speed and
acceleration bounds. It stops at each waypoint, intentionally avoiding hidden
corner-cutting. A seven-phase S-curve generator is also available for bounded jerk. Vehicle
attitude/motor constraints, wind-aware replanning and continuous collision
checks remain future work. Tests are in
`tests/test_trajectory.py`.


### 15-state error-state navigation EKF

`hud/simulation/ekf.py` implements an error-state EKF with ENU position and
velocity, a world-from-body quaternion, accelerometer and gyro bias states,
15×15 covariance propagation, and sequential GNSS position/velocity,
barometer-altitude, and magnetometer-heading updates. Drone Command now runs
the synthetic IMU through this estimator and displays estimated attitude;
GNSS and barometer corrections are applied at slower simulated sensor rates.
This is a teaching implementation and has not been validated against flight
logs, hardware sensors, or a reference navigation stack. Tests are in
`tests/test_error_state_ekf.py`.


### Mission Navigation HUD integration

The Mission & Navigation page now runs its own isolated educational quadrotor
simulation. Start Mission performs automatic takeoff, follows guarded 3-D
waypoints using the position controller, returns horizontally to home, and
lands. Pause engages position hold; Resume continues the mission; Return Home
requests RTL; Abort disarms the simulated vehicle. The page reports mission
state and ENU position. This remains a local simulation only and does not send
commands to any aircraft. The return-home arrival test checks horizontal
arrival before the landing phase.


### Obstacle-aware mission route integration

`hud/simulation/mission_planner.py` builds a 3-D voxel map containing a
full-height obstacle wall and a constrained corridor, then plans and smooths
a route with 26-connected A*. The Mission & Navigation page now creates its
waypoint list from that planned route and flies it in the local position-hold
simulation before RTL and landing. The map and dynamics remain synthetic;
the planner does not yet account for continuous vehicle footprint, wind,
stopping distance, or moving obstacles. Tests are in
`tests/test_mission_planner.py`.


### Integrated mission simulation core

`hud/simulation/mission_simulation.py` is the testable, GUI-independent
integration of the voxel-planned route, mission state machine, position
controller, quadrotor physics and battery model. It supports takeoff, waypoint
tracking, pause/hold, resume, RTL, GNSS/link/battery guards, controlled landing,
and controlled abort landing. The Mission & Navigation page delegates its
controls and 20 Hz updates to this core. End-to-end lifecycle tests are in
`tests/test_mission_simulation.py`.

## 11  Vision HUD

Open the last tab in `python app.py` or embed `hud.pages.vision.VisionPage`.
This simulation uses generated portraits, object positions and fixed example
scores. It has no camera, identification model or connection to flight controls.

- Face Recognition cycles between two synthetic samples.
- Object Recognition lets you select an ID in the yard or the list.
- Target Search filters the list and overlay by class and minimum score.
- Track Selected opens Target Tracking with the selected ID and a five-second
  position trail in scene coordinates. Pause freezes the simulation.

Run the widget test with `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests`.
