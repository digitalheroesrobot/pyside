"""Normalization and validation for AEROS command-center telemetry snapshots."""

from datetime import datetime, timezone


VALID_STATES = {"ACTIVE", "NOMINAL", "CAUTION", "OFFLINE"}


def normalize_snapshot(payload, source="EXTERNAL"):
    """Return a stable UI schema without inventing missing live measurements."""
    if not isinstance(payload, dict):
        raise TypeError("Telemetry snapshot must be a dictionary.")

    assets = []
    for raw in payload.get("assets", []):
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        asset = dict(raw)
        asset["id"] = str(asset["id"])
        asset["type"] = str(asset.get("type", "UNKNOWN"))
        state = str(asset.get("status", "UNKNOWN")).upper()
        asset["status"] = state if state in VALID_STATES else "CAUTION"
        for field in ("x", "y", "heading", "battery", "link"):
            if field in asset and asset[field] is not None:
                asset[field] = float(asset[field])
        asset.setdefault("mission", "UNASSIGNED")
        assets.append(asset)

    routes = []
    for raw in payload.get("routes", []):
        if not isinstance(raw, dict):
            continue
        points = raw.get("points", [])
        if len(points) < 2:
            continue
        clean_points = []
        for point in points:
            if isinstance(point, (list, tuple)) and len(point) >= 2:
                clean_points.append([float(point[0]), float(point[1])])
        if len(clean_points) >= 2:
            routes.append(
                {
                    "asset_id": str(raw.get("asset_id", "")),
                    "points": clean_points,
                }
            )

    zones = []
    for raw in payload.get("zones", []):
        if not isinstance(raw, dict):
            continue
        if not all(key in raw for key in ("x", "y", "radius")):
            continue
        zones.append(
            {
                "name": str(raw.get("name", "ZONE")),
                "x": float(raw["x"]),
                "y": float(raw["y"]),
                "radius": max(0.0, float(raw["radius"])),
                "severity": str(raw.get("severity", "CAUTION")).upper(),
            }
        )

    now = (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )
    return {
        "assets": assets,
        "alerts": [
            dict(item) for item in payload.get("alerts", []) if isinstance(item, dict)
        ],
        "events": [
            dict(item) for item in payload.get("events", []) if isinstance(item, dict)
        ],
        "routes": routes,
        "zones": zones,
        "source": str(payload.get("source", source)).upper(),
        "received_at": str(payload.get("received_at", now)),
    }
