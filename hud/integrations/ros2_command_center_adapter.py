"""Optional ROS 2 JSON snapshot subscriber for the AEROS command center.

The adapter is receive-only. It never publishes motion, mission, or actuator commands.
Expected message type: std_msgs/msg/String containing a normalized JSON snapshot.
"""

import json

from PySide6.QtCore import QObject, QTimer, Signal

from hud.simulation.command_center_data import normalize_snapshot


class Ros2SnapshotAdapter(QObject):
    snapshot_received = Signal(dict)
    connection_changed = Signal(bool, str)

    def __init__(self, parent=None, topic="/aeros/command_center/snapshot"):
        super().__init__(parent)
        self.topic = topic
        self._rclpy = None
        self._node = None
        self._subscription = None
        self._timer = QTimer(self)
        self._timer.setInterval(20)
        self._timer.timeout.connect(self._spin_once)
        self._initialized_here = False

    def start(self):
        try:
            import rclpy
            from rclpy.node import Node
            from std_msgs.msg import String
        except ImportError as exc:
            raise RuntimeError(
                "ROS 2 Python packages are unavailable. Source the ROS 2 environment first."
            ) from exc

        self._rclpy = rclpy
        if not rclpy.ok():
            rclpy.init(args=None)
            self._initialized_here = True

        class SnapshotNode(Node):
            pass

        self._node = SnapshotNode("aeros_command_center_bridge")
        self._subscription = self._node.create_subscription(
            String, self.topic, self._on_message, 10
        )
        self._timer.start()
        self.connection_changed.emit(True, f"Subscribed to {self.topic}")

    def _on_message(self, message):
        try:
            payload = json.loads(message.data)
            snapshot = normalize_snapshot(payload, source="ROS2")
        except (ValueError, TypeError, KeyError) as exc:
            self.connection_changed.emit(False, f"Invalid snapshot: {exc}")
            return
        snapshot["source"] = "ROS2"
        self.snapshot_received.emit(snapshot)

    def _spin_once(self):
        if self._node is None or self._rclpy is None:
            return
        try:
            self._rclpy.spin_once(self._node, timeout_sec=0.0)
        except Exception as exc:
            self._timer.stop()
            self.connection_changed.emit(False, str(exc))

    def stop(self):
        self._timer.stop()
        if self._node is not None:
            self._node.destroy_node()
            self._node = None
        if self._rclpy is not None and self._initialized_here and self._rclpy.ok():
            self._rclpy.shutdown()
        self._subscription = None
        self._rclpy = None
        self._initialized_here = False
        self.connection_changed.emit(False, "Disconnected")
