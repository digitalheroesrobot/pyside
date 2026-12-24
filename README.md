# PySide HUD Components

Reusable PySide6 HUD components and operator pages for drones, robots, and industrial control stations.

## Drone Control HUD

- Central interactive 3D quadcopter model (orbit, pan, zoom).
- Reusable telemetry cards, status pills, and HUD action buttons.
- Flight telemetry, attitude, GPS, battery, link, and manual-input panels.
- Dark, high-contrast operator interface with application-specific logic isolated in a page.

The drone is constructed from 3D mesh geometry at runtime, not displayed as a flat illustration. Replace the procedural mesh with a vehicle CAD model when one is selected.

## Run

Python 3.10+, PySide6, pyqtgraph OpenGL, PyOpenGL, and NumPy.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

## Structure

```text
app.py
hud/
  theme.py
  components.py
  drone_control.py
requirements.txt
```

Reuse widgets:

```python
from hud.components import HudButton, StatusPill, TelemetryCard, Drone3DView
```

## Hardware safety

This is a UI prototype. All flight actions and telemetry are simulated locally. No autopilot, radio, network, or physical drone is connected. A vehicle adapter and independent safety validation are required before real hardware operation.
