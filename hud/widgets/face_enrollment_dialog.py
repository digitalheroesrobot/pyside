"""AEROS HUD-styled consent dialog for local face enrollment."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)


class FaceEnrollmentDialog(QDialog):
    """Collect an identity label and explicit consent before enrollment."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AEROS // FACE ENROLLMENT")
        self.setModal(True)
        self.setMinimumWidth(520)
        self.setStyleSheet(
            """
            QDialog {
                background: #06131d;
                color: #dffaff;
                border: 1px solid #39717d;
            }
            QFrame#Shell {
                background: #091b27;
                border: 1px solid #244655;
            }
            QLabel#Kicker {
                color: #66dcd8;
                font-family: 'DejaVu Sans Mono';
                font-size: 9px;
                font-weight: 900;
                letter-spacing: 1px;
            }
            QLabel#Title {
                color: #edffff;
                font-size: 17px;
                font-weight: 900;
                letter-spacing: 1.4px;
            }
            QLabel#Body {
                color: #9eb9c5;
                font-size: 10px;
            }
            QLabel#Privacy {
                color: #7f9eaa;
                font-size: 9px;
            }
            QLabel#Status {
                color: #73e9df;
                background: #0a2730;
                border: 1px solid #285b63;
                padding: 8px;
                font-family: 'DejaVu Sans Mono';
                font-size: 9px;
                font-weight: 800;
            }
            QLineEdit {
                background: #04111a;
                border: 1px solid #376574;
                border-radius: 2px;
                padding: 11px;
                color: #f0ffff;
                selection-background-color: #17616a;
                font-size: 12px;
            }
            QLineEdit:focus { border: 1px solid #6affef; }
            QCheckBox {
                color: #c1dce4;
                spacing: 9px;
                font-size: 10px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid #4a7782;
                background: #071722;
            }
            QCheckBox::indicator:checked {
                background: #54e5d8;
                border: 1px solid #a4fff6;
            }
            QPushButton {
                min-width: 118px;
                background: #102b38;
                border: 1px solid #3a6875;
                border-radius: 2px;
                color: #d8faff;
                padding: 10px 14px;
                font-size: 9px;
                font-weight: 900;
                letter-spacing: .7px;
            }
            QPushButton:hover { border-color: #75fff0; color: #ffffff; }
            QPushButton#Begin {
                background: #54e5d8;
                border-color: #a4fff6;
                color: #06202a;
            }
            QPushButton#Begin:disabled {
                background: #203a40;
                border-color: #34545b;
                color: #789097;
            }
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        shell = QFrame()
        shell.setObjectName("Shell")
        panel = QVBoxLayout(shell)
        panel.setContentsMargins(18, 17, 18, 17)
        panel.setSpacing(12)

        top = QHBoxLayout()
        kicker = QLabel("AEROS  /  BIOMETRIC SECURITY")
        kicker.setObjectName("Kicker")
        top.addWidget(kicker)
        top.addStretch()
        state = QLabel("LOCAL ENROLLMENT")
        state.setObjectName("Kicker")
        top.addWidget(state)
        panel.addLayout(top)

        title = QLabel("REGISTER NEW IDENTITY")
        title.setObjectName("Title")
        panel.addWidget(title)

        intro = QLabel(
            "Enter a subject label, confirm permission, then align one face with "
            "the live camera. The system collects multiple quality-checked samples."
        )
        intro.setObjectName("Body")
        intro.setWordWrap(True)
        panel.addWidget(intro)

        panel.addWidget(self._label("SUBJECT NAME"))
        self.name = QLineEdit()
        self.name.setPlaceholderText("Enter full name or approved subject label")
        self.name.setClearButtonEnabled(True)
        panel.addWidget(self.name)

        consent_row = QHBoxLayout()
        self.consent = QCheckBox(
            "I confirm that this person has explicitly agreed to face enrollment."
        )
        self.consent.setChecked(False)
        self.consent.stateChanged.connect(self._update_begin_state)
        consent_row.addWidget(self.consent, 1)
        panel.addLayout(consent_row)

        privacy = QLabel(
            "PRIVACY PROTOCOL  /  Processing remains on this computer. Raw camera "
            "frames are not saved. Only a numerical face template and the entered "
            "label are stored in the local identity database. Register only with "
            "the person's knowledge and permission."
        )
        privacy.setObjectName("Privacy")
        privacy.setWordWrap(True)
        panel.addWidget(privacy)

        status = QLabel("READY  /  CONSENT REQUIRED  /  CAMERA MUST BE ONLINE")
        status.setObjectName("Status")
        panel.addWidget(status)

        root.addWidget(shell)

        buttons = QHBoxLayout()
        buttons.addStretch()
        self.cancel_button = QPushButton("CANCEL")
        self.cancel_button.clicked.connect(self.reject)
        buttons.addWidget(self.cancel_button)
        self.begin_button = QPushButton("BEGIN ENROLLMENT  →")
        self.begin_button.setObjectName("Begin")
        self.begin_button.setEnabled(False)
        self.begin_button.clicked.connect(self.accept)
        buttons.addWidget(self.begin_button)
        root.addLayout(buttons)

        self.name.textChanged.connect(self._update_begin_state)
        self.name.returnPressed.connect(self._accept_if_valid)
        self.name.setFocus()

    @staticmethod
    def _label(text):
        label = QLabel(text)
        label.setObjectName("Kicker")
        return label

    def _update_begin_state(self, *_):
        self.begin_button.setEnabled(
            bool(self.name.text().strip()) and self.consent.isChecked()
        )

    def _accept_if_valid(self):
        if self.begin_button.isEnabled():
            self.accept()

    def values(self):
        return self.name.text().strip(), self.consent.isChecked()
