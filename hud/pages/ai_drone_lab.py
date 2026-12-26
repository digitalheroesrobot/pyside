"""AEROS AI laboratory for repeatable 3-D UAV path-planning experiments."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen, QBrush
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hud.simulation.ai_planning import create_demo_obstacle_field, plan_path_3d
from hud.widgets.panels import HudPanel


class PathExperimentView(QWidget):
    """Top-down tactical projection of a genuine 3-D voxel planning problem."""

    COLORS = {
        "A*": "#55eaff",
        "RRT*": "#a7ff54",
        "POTENTIAL FIELD": "#ffbd65",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(560, 430)
        self.grid, self.start, self.goal = create_demo_obstacle_field()
        self.results = []

    def set_results(self, results):
        self.results = list(results)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = self.rect()
        painter.fillRect(bounds, QColor("#06111a"))
        margin = 34
        cell = min(
            (bounds.width() - margin * 2) / self.grid.width,
            (bounds.height() - margin * 2) / self.grid.height,
        )
        ox = (bounds.width() - cell * self.grid.width) / 2
        oy = (bounds.height() - cell * self.grid.height) / 2

        painter.setPen(QPen(QColor("#102b39"), 1))
        for x in range(self.grid.width + 1):
            px = int(ox + x * cell)
            painter.drawLine(px, int(oy), px, int(oy + cell * self.grid.height))
        for y in range(self.grid.height + 1):
            py = int(oy + y * cell)
            painter.drawLine(int(ox), py, int(ox + cell * self.grid.width), py)

        for x, y, z in self.grid.blocked:
            if z != self.grid.depth - 1:
                continue
            painter.fillRect(
                int(ox + x * cell + 1),
                int(oy + (self.grid.height - 1 - y) * cell + 1),
                max(1, int(cell - 1)),
                max(1, int(cell - 1)),
                QColor("#263d4b"),
            )

        for result in self.results:
            path = result["path"]
            if not path:
                continue
            color = QColor(self.COLORS[result["algorithm"]])
            painter.setPen(
                QPen(
                    color,
                    2.8,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            points = [
                (
                    int(ox + (x + 0.5) * cell),
                    int(oy + (self.grid.height - 1 - y + 0.5) * cell),
                )
                for x, y, z in path
            ]
            for first, second in zip(points, points[1:]):
                painter.drawLine(first[0], first[1], second[0], second[1])
            for px, py in points[:: max(1, len(points) // 18)]:
                painter.setBrush(QBrush(color))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(px - 2, py - 2, 4, 4)

        for point, color, label in (
            (self.start, "#55eaff", "START"),
            (self.goal, "#ff667d", "GOAL"),
        ):
            px = int(ox + (point[0] + 0.5) * cell)
            py = int(oy + (self.grid.height - 1 - point[1] + 0.5) * cell)
            painter.setPen(QPen(QColor(color), 2))
            painter.setBrush(QBrush(QColor(color)))
            painter.drawEllipse(px - 6, py - 6, 12, 12)
            painter.drawText(px + 10, py - 8, label)
        painter.setPen(QColor("#7895a6"))
        painter.drawText(12, 19, "3D VOXEL WORLD  /  TOP-DOWN PROJECTION")
        painter.drawText(
            12, bounds.height() - 10, "OBSTACLES: SOLID VOXELS  |  ALTITUDE LAYERS: 0–7"
        )
        painter.end()


class AIDroneLabPage(QWidget):
    """Standalone algorithm experiment page; existing flight controls are untouched."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _panel(self, title, subtitle=None):
        panel = HudPanel(title, subtitle, self, margins=(13, 11, 13, 11), spacing=9)
        return panel, panel.content_layout

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("AEROS  /  AI DRONE LAB")
        title.setStyleSheet(
            "font-size:20px;font-weight:900;letter-spacing:3px;color:#e7f3f7"
        )
        header.addWidget(title)
        header.addStretch()
        self.status = QLabel("EXPERIMENT READY  /  DETERMINISTIC SCENARIO")
        self.status.setStyleSheet(
            "color:#55d9ce;font-size:9px;font-weight:800;letter-spacing:1px"
        )
        header.addWidget(self.status)
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(12)
        root.addLayout(body, 1)

        map_panel, map_layout = self._panel(
            "3D obstacle avoidance experiment",
            "Identical start, goal, occupancy map and collision checks for every planner",
        )
        self.view = PathExperimentView()
        map_layout.addWidget(self.view, 1)
        legend = QHBoxLayout()
        for name, color in self.view.COLORS.items():
            item = QLabel("●  " + name)
            item.setStyleSheet(f"color:{color};font-size:10px;font-weight:800;")
            legend.addWidget(item)
        legend.addStretch()
        map_layout.addLayout(legend)
        body.addWidget(map_panel, 3)

        side = QVBoxLayout()
        body.addLayout(side, 1)
        control_panel, controls = self._panel("Algorithm configuration")
        self.algorithm = QComboBox()
        self.algorithm.addItems(["A*", "RRT*", "POTENTIAL FIELD"])
        controls.addWidget(QLabel("PATH PLANNER"))
        controls.addWidget(self.algorithm)
        self.run_button = QPushButton("RUN SELECTED ALGORITHM")
        self.run_button.setObjectName("PrimaryButton")
        self.run_button.clicked.connect(self._run_selected)
        controls.addWidget(self.run_button)
        self.compare_button = QPushButton("COMPARE ALL ALGORITHMS")
        self.compare_button.clicked.connect(self._compare_all)
        controls.addWidget(self.compare_button)
        self.reset_button = QPushButton("CLEAR RESULTS")
        self.reset_button.clicked.connect(self._clear_results)
        controls.addWidget(self.reset_button)
        controls.addSpacing(8)
        controls.addWidget(QLabel("WORLD / 32 × 22 × 8 VOXELS"))
        controls.addWidget(QLabel("START  (2, 3, 2)"))
        controls.addWidget(QLabel("GOAL   (29, 18, 5)"))
        side.addWidget(control_panel)

        results_panel, result_layout = self._panel(
            "Performance telemetry",
            "Planning time is wall-clock time on this computer",
        )
        self.result_labels = {}
        for key, caption in (
            ("success", "RESULT"),
            ("path_length", "PATH LENGTH"),
            ("elapsed_ms", "COMPUTE TIME"),
            ("expanded", "NODES EXPANDED"),
            ("waypoints", "PATH WAYPOINTS"),
        ):
            line = QHBoxLayout()
            label = QLabel(caption)
            label.setStyleSheet("color:#7893a5;font-size:9px;font-weight:800;")
            value = QLabel("—")
            value.setAlignment(Qt.AlignmentFlag.AlignRight)
            value.setStyleSheet("color:#eaf4f7;font-size:12px;font-weight:800;")
            line.addWidget(label)
            line.addStretch()
            line.addWidget(value)
            result_layout.addLayout(line)
            self.result_labels[key] = value
        side.addWidget(results_panel)

        self.comparison = QLabel(
            "Run an algorithm or compare all three planners to populate the experiment results."
        )
        self.comparison.setWordWrap(True)
        self.comparison.setStyleSheet("color:#91aab8;font-size:10px;")
        result_layout.addWidget(self.comparison)
        side.addStretch()

        footer = QLabel(
            "EDUCATIONAL GEOMETRIC PLANNING ONLY  /  NOT A FLIGHT-CONTROL OR COLLISION-CERTIFICATION SYSTEM"
        )
        footer.setStyleSheet(
            "color:#718b9a;font-size:8px;font-weight:800;letter-spacing:1px;"
        )
        root.addWidget(footer)

    def _execute(self, algorithm):
        result = plan_path_3d(
            self.view.grid, self.view.start, self.view.goal, algorithm
        )
        return result

    def _run_selected(self):
        self.run_button.setEnabled(False)
        self.compare_button.setEnabled(False)
        try:
            result = self._execute(self.algorithm.currentText())
            self.view.set_results([result])
            self._show_result(result)
            self.status.setText(
                "PATH FOUND  /  " + result["algorithm"]
                if result["success"]
                else "NO PATH  /  " + result["algorithm"]
            )
        finally:
            self.run_button.setEnabled(True)
            self.compare_button.setEnabled(True)

    def _compare_all(self):
        self.run_button.setEnabled(False)
        self.compare_button.setEnabled(False)
        try:
            results = [
                self._execute(name) for name in ("A*", "RRT*", "POTENTIAL FIELD")
            ]
            self.view.set_results(results)
            successful = [item for item in results if item["success"]]
            best = (
                min(successful, key=lambda item: item["path_length"])
                if successful
                else None
            )
            self.comparison.setText(
                "BEST ROUTE LENGTH: "
                + (
                    f"{best['algorithm']}  /  {best['path_length']:.2f} voxels"
                    if best
                    else "NO SUCCESSFUL ROUTE"
                )
                + "\n"
                + " | ".join(
                    f"{item['algorithm']}: "
                    f"{'PASS' if item['success'] else 'NO PATH'} "
                    f"({item['elapsed_ms']:.1f} ms)"
                    for item in results
                )
            )
            self._show_result(results[0])
            self.status.setText("COMPARISON COMPLETE  /  3 PLANNERS")
        finally:
            self.run_button.setEnabled(True)
            self.compare_button.setEnabled(True)

    def _show_result(self, result):
        self.result_labels["success"].setText(
            "PASS" if result["success"] else "NO PATH"
        )
        self.result_labels["success"].setStyleSheet(
            "color:#a7ff54;font-size:12px;font-weight:900;"
            if result["success"]
            else "color:#ff7182;font-size:12px;font-weight:900;"
        )
        self.result_labels["path_length"].setText(f"{result['path_length']:.2f} voxels")
        self.result_labels["elapsed_ms"].setText(f"{result['elapsed_ms']:.2f} ms")
        self.result_labels["expanded"].setText(f"{result['expanded']:,}")
        self.result_labels["waypoints"].setText(str(result["waypoints"]))

    def _clear_results(self):
        self.view.set_results([])
        for label in self.result_labels.values():
            label.setText("—")
        self.comparison.setText(
            "Results cleared. Run a planner to begin a new experiment."
        )
        self.status.setText("EXPERIMENT READY  /  RESULTS CLEARED")
