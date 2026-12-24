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

## Real 3D drone asset

The central viewport loads the **Quad-Rotor Recon Drone** GLB model from tevy. It is a multi-part 3D model with a gimbal and independently modelled rotors, 10,512 triangles, and a CC0 1.0 license. The pinned v1 asset is downloaded once and cached locally:

- Model: https://tevy.dev/models/quad-rotor-recon-drone/v1/lod0.glb
- Asset details and license: https://tevy.dev/models/quad-rotor-recon-drone
- License: https://creativecommons.org/publicdomain/zero/1.0/

The model is downloaded at runtime on first launch; internet access is required once. If download or parsing fails, the viewport reports the failure instead of silently presenting the old procedural drone as the real asset.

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
