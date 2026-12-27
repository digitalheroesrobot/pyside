"""Interactive synthetic vision console. No sensor or flight-control access."""

from math import sin, cos, pi
from PySide6.QtCore import Qt, QPointF, QRectF, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QFont, QLinearGradient, QPolygonF
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QButtonGroup,
    QComboBox,
    QSlider,
    QListWidget,
    QFrame,
)

CYAN = "#59efdb"
AMBER = "#ffbf67"
MODES = ("FACE RECOGNITION", "OBJECT RECOGNITION", "TARGET TRACKING", "TARGET SEARCH")
# Demo ID, class, simulated score, scene origin
OBJECTS = [
    ("V-01", "Truck", 98, 230, 235),
    ("C-02", "Container", 94, 635, 140),
    ("V-03", "Truck", 89, 590, 395),
    ("C-04", "Container", 83, 156, 425),
    ("D-05", "Drone", 76, 410, 120),
]
FACES = [("F-01", "Sample A", 97, 400, 260), ("F-02", "Sample B", 86, 400, 260)]


def position(item, t):
    key, kind, _, x, y = item
    if kind == "Truck":
        x += 140 * sin(t * 0.45 + (pi if key == "V-03" else 0))
    if kind == "Drone":
        x += 95 * cos(t)
        y += 55 * sin(t)
    return QPointF(x, y)


def brackets(p, r, color):
    p.setPen(QPen(QColor(color), 2))
    for x, dx in [(r.left(), 15), (r.right(), -15)]:
        for y, dy in [(r.top(), 15), (r.bottom(), -15)]:
            p.drawPolyline(
                QPolygonF([QPointF(x + dx, y), QPointF(x, y), QPointF(x, y + dy)])
            )


class Monitor(QWidget):
    picked = Signal(str)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(550, 370)
        self.t = 0
        self.mode = 0
        self.items = []
        self.active = None
        self.path = []
        self.setCursor(Qt.CursorShape.CrossCursor)

    def scale_factor(self):
        return min(self.width() / 800, self.height() / 520)

    def mousePressEvent(self, event):
        if not self.mode:
            return
        point = (
            event.position() - QPointF(self.width() / 2, self.height() / 2)
        ) / self.scale_factor() + QPointF(400, 260)
        for item in reversed(self.items):
            if (point - position(item, self.t)).manhattanLength() < 75:
                self.picked.emit(item[0])
                break

    def portrait(self, p):
        if not self.active:
            return
        p.save()
        p.translate(400, 252)
        width = 125 if self.active[0] == "F-01" else 109
        # Ellipsoid mesh with tapered jaw and a raised nose.
        for i in range(-24, 25):
            lat = i * pi / 52
            line = QPolygonF()
            for j in range(-26, 27):
                lon = j * pi / 54
                z = cos(lat) * cos(lon)
                x = width * cos(lat) * sin(lon) * (1 - 0.22 * max(0, sin(lat)))
                y = 169 * sin(lat)
                relief = max(0, 1 - abs(x) / 24) * max(0, 1 - abs(y - 28) / 62)
                line.append(
                    QPointF(
                        x + sin(self.t * 0.7) * (z * 18 + relief * 22), y + relief * 10
                    )
                )
            p.setPen(QColor("#327b82"))
            p.drawPolyline(line)
            p.setPen(QPen(QColor("#8fd7da"), 1.8))
            p.drawPoints(line)
        p.translate(18 * sin(self.t * 0.7), 0)
        p.setPen(QPen(QColor(CYAN), 2))
        for s in (-1, 1):
            p.drawEllipse(QPointF(s * 49, -27), 23, 8)
            p.drawEllipse(QPointF(s * 49, -27), 5, 5)
            p.drawLine(s * 22, -46, s * 73, -54)
        p.drawPolyline(QPolygonF([QPointF(-14, 28), QPointF(0, 35), QPointF(14, 28)]))
        p.drawArc(-39, 55, 78, 24, 190 * 16, 160 * 16)
        p.restore()
        brackets(p, QRectF(246, 60, 308, 384), CYAN)

    def yard(self, p):
        p.fillRect(0, 184, 800, 266, QColor("#182e39"))
        for y in (185, 290, 344, 448):
            p.fillRect(0, y, 800, 2, QColor("#49606a"))
        for x in range(0, 800, 47):
            p.fillRect(x, 316, 24, 3, QColor("#899181"))
        for x, y in [(35, 62), (197, 62), (540, 58), (30, 466), (525, 463)]:
            p.fillRect(x + 8, y + 9, 144, 90, QColor("#030d18"))
            p.fillRect(x, y, 144, 90, QColor("#284452"))
            for j in range(6, 144, 9):
                p.fillRect(x + j, y, 2, 90, QColor("#375865"))
        for item in OBJECTS:
            p.save()
            p.translate(position(item, self.t))
            p.setPen(QColor("#94acb2"))
            if item[1] == "Drone":
                for x in (-18, 18):
                    for y in (-18, 18):
                        p.drawLine(0, 0, x, y)
                        p.drawEllipse(QPointF(x, y), 11, 11)
                p.fillRect(-7, -10, 14, 20, QColor("#a9c9ca"))
            elif item[1] == "Truck":
                p.fillRect(-38, -12, 81, 36, QColor("#07141b"))
                p.fillRect(-42, -18, 59, 35, QColor("#8ba4ac"))
                p.fillRect(19, -16, 21, 31, QColor("#cb985c"))
                p.fillRect(30, -12, 6, 24, QColor("#203540"))
            else:
                p.fillRect(-41, -17, 82, 34, QColor("#996446"))
                for x in range(-37, 40, 6):
                    p.drawLine(x, -15, x, 15)
            p.restore()
        if len(self.path) > 1:
            p.setPen(QPen(QColor(AMBER), 2))
            p.drawPolyline(QPolygonF(self.path))
        for item in self.items:
            pt = position(item, self.t)
            r = QRectF(pt.x() - 52, pt.y() - 35, 104, 70)
            color = AMBER if item == self.active else CYAN
            brackets(p, r, color)
            p.fillRect(QRectF(r.x(), r.y() - 20, 104, 19), QColor("#061520"))
            p.drawText(r.topLeft() + QPointF(5, -6), f"{item[0]}   {item[2]}%")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#081822"))
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(self.scale_factor(), self.scale_factor())
        p.translate(-400, -260)
        p.setClipRect(0, 0, 800, 520)
        p.setFont(QFont("DejaVu Sans Mono", 10))
        if self.mode:
            self.yard(p)
        else:
            self.portrait(p)
        p.setPen(QColor(98, 189, 211, 25))
        for x in range(0, 801, 40):
            p.drawLine(x, 0, x, 520)
        for y in range(0, 521, 40):
            p.drawLine(0, y, 800, y)
        if self.mode in (0, 3):
            y = int(self.t * 115 % 520)
            g = QLinearGradient(0, y - 64, 0, y)
            g.setColorAt(0, QColor(55, 240, 211, 0))
            g.setColorAt(1, QColor(55, 240, 211, 55))
            p.fillRect(0, y - 64, 800, 64, g)
            p.fillRect(0, y, 800, 1, QColor(CYAN))
        if self.mode == 2 and self.active:
            pt = position(self.active, self.t)
            p.setPen(QColor(AMBER))
            p.drawEllipse(pt, 65, 65)
            p.drawLine(QPointF(pt.x(), 0), pt - QPointF(0, 65))
            p.drawLine(QPointF(0, pt.y()), pt - QPointF(65, 0))
        for y in (0, 482):
            p.fillRect(0, y, 800, 38, QColor("#081824"))
        brackets(p, QRectF(2, 2, 796, 516), CYAN)
        p.drawText(20, 25, "SIM  /  " + MODES[self.mode])
        p.drawText(657, 25, f"T + {self.t:06.1f} s")
        p.drawText(
            20, 507, "NO MATCH" if not self.items else f"{len(self.items):02}  MATCHES"
        )
        p.drawText(610, 507, "GRID   800 × 520")
        p.end()


class VisionPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
        QPushButton,QComboBox,QListWidget { background:#0e2130; border:1px solid #284553;
        padding:10px; color:#b0cbd6; font-weight:600; border-radius:4px }
        QPushButton:hover { border-color:#59efdb }
        QPushButton:checked,QListWidget::item:selected { background:#123d40; color:#62f4dc; border:1px solid #3ebbaa }
        QListWidget::item { padding:10px }
        QLabel { background:transparent; color:#95b4c5; font-weight:600 }
        QSlider::groove:horizontal {height:4px;background:#284553}
        QSlider::handle:horizontal {width:12px;margin:-6px 0;background:#59efdb}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(14)
        head = QHBoxLayout()
        root.addLayout(head)
        title = QLabel("VISION  /  ANALYSIS")
        title.setStyleSheet("font-size:20px;color:#e1f6ff;letter-spacing:2px")
        head.addWidget(title)
        head.addStretch()
        sim = QLabel("●   SIMULATION    /    SYNTHETIC DATA      ")
        sim.setStyleSheet("color:#ffbf67")
        head.addWidget(sim)
        self.pause = QPushButton("Ⅱ   PAUSE")
        self.pause.setCheckable(True)
        self.pause.toggled.connect(self.toggle)
        head.addWidget(self.pause)
        bar = QHBoxLayout()
        root.addLayout(bar)
        self.group = QButtonGroup(self)
        for i, name in enumerate(MODES):
            b = QPushButton(f"0{i + 1}     {name}")
            b.setCheckable(True)
            b.setMinimumHeight(46)
            self.group.addButton(b, i)
            bar.addWidget(b, 1)
        self.group.idClicked.connect(self.change)
        body = QHBoxLayout()
        root.addLayout(body, 1)
        self.view = Monitor()
        body.addWidget(self.view, 1)
        panel = QFrame()
        panel.setObjectName("Panel")
        panel.setFixedWidth(344)
        body.addWidget(panel)
        side = QVBoxLayout(panel)
        side.setContentsMargins(18, 18, 18, 18)
        side.setSpacing(12)
        self.label = QLabel()
        self.threshold = QSlider(Qt.Orientation.Horizontal)
        self.threshold.setRange(0, 100)
        self.threshold.setValue(70)
        self.kind = QComboBox()
        self.kind.addItems(["All classes", "Truck", "Container", "Drone"])
        self.results = QListWidget()
        self.results.setMinimumHeight(210)
        self.detail = QLabel()
        self.detail.setStyleSheet("font: bold 14px monospace;color:#59efdb")
        self.action = QPushButton()
        for w in (
            self.label,
            self.threshold,
            self.kind,
            QLabel("MATCHES    /    SELECT ID"),
            self.results,
            QLabel("SELECTION    /    TELEMETRY"),
            self.detail,
            self.action,
        ):
            side.addWidget(w)
        self.hint = QLabel()
        root.addWidget(self.hint)
        self.results.currentRowChanged.connect(self.select)
        self.view.picked.connect(self.pick)
        self.kind.currentIndexChanged.connect(self.refresh)
        self.threshold.valueChanged.connect(self.refresh)
        self.action.clicked.connect(self.advance)
        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.tick)
        self.change(0)

    def change(self, mode):
        self.group.button(mode).setChecked(True)
        self.view.mode = mode
        self.kind.setVisible(mode == 3)
        self.action.setText(
            ("NEXT SAMPLE", "TRACK SELECTED", "RETURN TO OBJECTS", "TRACK SELECTED")[
                mode
            ]
        )
        self.hint.setText(
            (
                "Select a synthetic face sample to inspect its mesh and simulated match score.",
                "Select an object in the scene or list to inspect its position.",
                "Amber trail shows recent positions. Select another ID to switch tracks.",
                "Filter by class and minimum score. Select a match to start tracking.",
            )[mode]
        )
        self.refresh()

    def advance(self):
        if self.view.mode == 0:
            self.results.setCurrentRow(
                (self.results.currentRow() + 1) % self.results.count()
            )
        else:
            self.change(1 if self.view.mode == 2 else 2)

    def refresh(self):
        v = self.view
        level = self.threshold.value()
        self.label.setText(f"MINIMUM MATCH SCORE      {level}%")
        v.items = [
            a
            for a in (OBJECTS if v.mode else FACES)
            if a[2] >= level
            and (
                v.mode != 3
                or not self.kind.currentIndex()
                or a[1] == self.kind.currentText()
            )
        ]
        self.results.blockSignals(True)
        self.results.clear()
        self.results.addItems(
            [f"{k}      {name:12}   {score}%" for k, name, score, *_ in v.items]
        )
        row = v.items.index(v.active) if v.active in v.items else (0 if v.items else -1)
        self.results.setCurrentRow(row)
        self.results.blockSignals(False)
        self.select(row)

    def pick(self, key):
        for i, a in enumerate(self.view.items):
            if a[0] == key:
                self.results.setCurrentRow(i)

    def select(self, row):
        v = self.view
        v.active = v.items[row] if row >= 0 else None
        v.path.clear()
        self.action.setEnabled(
            len(v.items) > 1 if not v.mode else bool(v.items) or v.mode == 2
        )
        self.display()

    def display(self):
        v = self.view
        info = "NO MATCH\nAdjust filters"
        if v.active:
            key, name, score, *_ = v.active
            pt = position(v.active, v.t)
            data = (
                f"X {pt.x():05.1f}    Y {pt.y():05.1f}" if v.mode else "SYNTHETIC FACE"
            )
            info = f"{key}   {name}   {score}%\n{data}"
        self.detail.setText(info)
        v.update()

    def tick(self):
        v = self.view
        v.t += 0.04
        if v.mode == 2 and v.active:
            v.path.append(position(v.active, v.t))
            v.path = v.path[-125:]
        self.display()

    def toggle(self, paused):
        self.pause.setText("▶   RESUME" if paused else "Ⅱ   PAUSE")
        if paused or not self.isVisible():
            self.timer.stop()
        else:
            self.timer.start()

    def showEvent(self, event):
        super().showEvent(event)
        self.toggle(self.pause.isChecked())

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)
