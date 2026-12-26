# AEROS Command Center ROS 2 Telemetry Input

The Command Center ROS 2 integration is currently **receive-only**. It subscribes to one `std_msgs/msg/String` topic and parses the message as UTF-8 JSON. It does not publish mission, velocity, actuator, or arm/disarm commands.

## Topic

- Default topic: `/aeros/command_center/snapshot`
- Message type: `std_msgs/msg/String`
- QoS depth: `10`
- The Qt page polls the ROS 2 executor with a short non-blocking `spin_once` interval.

## JSON contract

Publish one complete snapshot per message:

```json
{
  "source": "ROS2",
  "received_at": "2026-12-26T05:00:00Z",
  "assets": [
    {
      "id": "UAV-01",
      "type": "MULTIROTOR",
      "status": "ACTIVE",
      "x": 185.2,
      "y": 260.4,
      "heading": 38.0,
      "battery": 87.0,
      "link": 96.0,
      "mission": "PERIMETER SURVEY",
      "mission_progress": 48,
      "trail": [[145.0, 225.0], [158.0, 236.0], [185.2, 260.4]]
    }
  ],
  "routes": [
    {
      "asset_id": "UAV-01",
      "points": [[185.2, 260.4], [260.0, 310.0], [360.0, 340.0]]
    }
  ],
  "zones": [
    {
      "name": "RESTRICTED A",
      "x": 590.0,
      "y": 390.0,
      "radius": 85.0,
      "severity": "RESTRICTED"
    }
  ],
  "alerts": [
    {
      "severity": "CAUTION",
      "message": "UAV-01 entered the caution boundary",
      "timestamp": "2026-12-26T05:00:00Z"
    }
  ],
  "events": [
    {
      "message": "Snapshot received from fleet bridge",
      "timestamp": "2026-12-26T05:00:00Z"
    }
  ]
}
```

## Coordinate and status conventions

- x, y, route points, trail points, zone centers and zone radii use meters in one shared local 2D map frame. The current tactical viewport displays x=0..1000 m and y=0..700 m; out-of-window points are clamped to the viewport edge.
- heading is degrees clockwise from the map's +Y/north axis.
- battery, link and mission_progress are percentages from 0 to 100. mission_progress is optional.
- Status values: ACTIVE, NOMINAL, CAUTION, OFFLINE.
- Zone severity: CAUTION or RESTRICTED.
- Include a new received_at value with every snapshot. The UI displays the latest source timestamp.
- Missing optional telemetry is not inferred by the normalizer. The UI may show its neutral fallback.

## Connect

1. Start the ROS 2 environment in the same shell used to launch the application.
2. Ensure rclpy and std_msgs are available to the application's Python interpreter.
3. Start the AEROS app and open **09 COMMAND CENTER**.
4. Select **CONNECT ROS 2**. The header changes to the ROS 2 subscription state, then to LIVE DATA after the first valid snapshot.
5. Publish snapshots to the topic above. Select **DISCONNECT ROS 2** to return to the clearly labelled simulated feed.

Example publisher command (replace the JSON with a valid single-line snapshot):

```bash
ros2 topic pub --once /aeros/command_center/snapshot std_msgs/msg/String "{data: '{\"source\":\"ROS2\",\"assets\":[{\"id\":\"UAV-01\",\"type\":\"MULTIROTOR\",\"status\":\"ACTIVE\",\"x\":10,\"y\":20,\"heading\":90,\"battery\":80,\"link\":95,\"mission\":\"TEST\"}]}' }"
```

## Safety boundary

The ROS 2 bridge only ingests telemetry. Mission assignment in the page is disabled while an external feed is active. No live command publisher or vehicle-control service is implemented in this phase. Validate coordinate frames, timestamps, sensor validity and stale-data behavior before using the display for operational decisions.
