APP_QSS = """
QWidget {
    background:#070d14;
    color:#dce8ef;
    font-family:'Inter','Segoe UI',sans-serif;
    font-size:12px;
}
QMainWindow { background:#070d14; }
QTabWidget::pane {
    background:#070d14;
    border:1px solid #1c3442;
    border-top:2px solid #39cfc5;
    border-radius:0 0 8px 8px;
    top:-1px;
}
QTabBar {
    background:#09131d;
}
QTabBar::tab {
    background:#0b1721;
    color:#718b9a;
    border:1px solid #1c3442;
    border-bottom:0;
    padding:12px 24px;
    margin-right:4px;
    min-width:150px;
    font-size:10px;
    font-weight:800;
    letter-spacing:1px;
}
QTabBar::tab:hover {
    color:#d9f5f2;
    background:#10232e;
}
QTabBar::tab:selected {
    color:#55e0d3;
    background:#10212b;
    border-color:#2c7778;
    border-top:2px solid #55e0d3;
}
QFrame#Panel {
    background:#0b1620;
    border:1px solid #1d3543;
    border-radius:9px;
}
QLabel#Eyebrow {
    color:#6f899b;
    font-size:9px;
    font-weight:800;
    letter-spacing:1.8px;
}
QLabel#PanelTitle {
    color:#d2e3eb;
    font-size:10px;
    font-weight:800;
    letter-spacing:1.2px;
}
QLabel#PanelSubtitle {
    color:#607d8d;
    font-size:8px;
    font-weight:700;
    letter-spacing:1px;
}
QLabel#MetricValue {
    color:#f0f7fa;
    font-size:25px;
    font-weight:700;
}
QLabel#MetricUnit, QLabel#Muted {
    color:#7893a5;
    font-size:10px;
}
QPushButton {
    border:1px solid #294352;
    border-radius:5px;
    padding:9px 13px;
    color:#c7d7e0;
    background:#10202b;
    font-weight:800;
}
QPushButton:hover {
    border-color:#45d9d0;
    color:white;
    background:#17303b;
}
QPushButton:pressed {
    background:#1b4148;
    border-color:#7af7ec;
}
QPushButton:focus {
    border:1px solid #55eaff;
}
QTabBar::tab:selected {
    color:#55e0d3;
    background:#10212b;
    border-color:#2c7778;
    border-top:2px solid #55e0d3;
}
QProgressBar::chunk {
    background:#43d8cb;
    border-radius:3px;
    margin:0;
}
QPushButton#PrimaryButton {
    color:#061216;
    background:#48e0d3;
    border-color:#48e0d3;
}
QPushButton#PrimaryButton:hover {
    background:#72f2e6;
    border-color:#72f2e6;
}
QPushButton#DangerButton {
    color:#fff0f0;
    background:#421d27;
    border-color:#a94356;
}
QProgressBar {
    background:#172630;
    border:0;
    border-radius:3px;
    height:5px;
}
QProgressBar::chunk {
    background:#43d8cb;
    border-radius:3px;
}
QSlider::groove:horizontal {
    height:4px;
    background:#263946;
}
QSlider::handle:horizontal {
    background:#4ce0d3;
    width:12px;
    margin:-5px 0;
    border-radius:6px;
}
QComboBox {
    background:#111e29;
    border:1px solid #2b4353;
    border-radius:4px;
    padding:7px;
}
QScrollBar:vertical {
    background:#09131d;
    width:8px;
    margin:0;
}
QScrollBar::handle:vertical {
    background:#294451;
    border-radius:4px;
    min-height:24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height:0;
}
"""
