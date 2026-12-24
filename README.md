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

This remains an educational simplified model. The sensor module currently adds configurable measurement noise, but it does not yet implement sensor bias random walks, vibration, magnetic-field modelling, a barometric pressure/temperature model, GPS multipath, or an EKF. Aerodynamic limitations include the absence of blade-element aerodynamics, propeller inflow, ground effect, and wind turbulence. The attitude loop is a basic PD teaching controller, and the complementary filter is a
teaching estimator rather than a full navigation EKF; neither is a certified autopilot. Parameters are illustrative and must be identified from a real airframe before any hardware work.
