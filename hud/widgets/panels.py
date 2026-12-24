"""Reusable layout primitives shared by AEROS HUD pages."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout


class HudPanel(QFrame):
    """Standard HUD panel with a title row and reusable content layout."""

    def __init__(self, title, subtitle=None, parent=None, margins=(14, 12, 14, 12), spacing=10):
        super().__init__(parent)
        self.setObjectName("Panel")
        self.content_layout = QVBoxLayout(self)
        self.content_layout.setContentsMargins(*margins)
        self.content_layout.setSpacing(spacing)

        heading = QHBoxLayout()
        self.title_label = QLabel(str(title).upper())
        self.title_label.setObjectName("PanelTitle")
        heading.addWidget(self.title_label)
        heading.addStretch(1)
        if subtitle:
            self.subtitle_label = QLabel(str(subtitle).upper())
            self.subtitle_label.setObjectName("PanelSubtitle")
            heading.addWidget(self.subtitle_label)
        self.content_layout.addLayout(heading)


class EyebrowLabel(QLabel):
    """Compact uppercase label for section metadata."""

    def __init__(self, text, parent=None):
        super().__init__(str(text).upper(), parent)
        self.setObjectName("Eyebrow")


class ValueLabel(QLabel):
    """Reusable high-contrast numeric or status value."""

    def __init__(self, text, color="#eaf4f7", size=17, parent=None):
        super().__init__(str(text), parent)
        self.setStyleSheet(
            f"color:{color};font-size:{int(size)}px;font-weight:800;"
            "font-family:'Inter','Segoe UI',sans-serif;"
        )


class MetricTile(QFrame):
    """Compact metric tile returning its value label for live updates."""

    def __init__(self, title, value="--", unit="", accent="#eaf4f7", parent=None):
        super().__init__(parent)
        self.setObjectName("MetricTile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(3)

        name = QLabel(str(title).upper())
        name.setObjectName("Eyebrow")
        layout.addWidget(name)

        value_row = QHBoxLayout()
        self.value_label = ValueLabel(value, accent, 20)
        self.unit_label = QLabel(str(unit))
        self.unit_label.setObjectName("MetricUnit")
        value_row.addWidget(self.value_label)
        value_row.addWidget(self.unit_label)
        value_row.addStretch(1)
        layout.addLayout(value_row)


class StatusRow(QFrame):
    """Reusable label/value status row with semantic state coloring."""

    COLORS = {
        "good": "#55dfc7",
        "warn": "#f0c56b",
        "bad": "#f17d8d",
        "neutral": "#8ba1ae",
    }

    def __init__(self, name, value, state="good", parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        label = QLabel(str(name).upper())
        label.setObjectName("StatusLabel")
        self.value_label = QLabel(str(value).upper())
        self.value_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        row.addWidget(label)
        row.addStretch(1)
        row.addWidget(self.value_label)
        self.set_state(state)

    def set_state(self, state):
        color = self.COLORS.get(state, self.COLORS["neutral"])
        self.value_label.setStyleSheet(
            f"color:{color};font-size:9px;font-weight:800;"
        )
