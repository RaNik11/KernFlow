from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QPushButton


class RefreshButton(QPushButton):
    refresh_clicked = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.setText("↻")
        self.setFixedSize(QSize(28, 28))
        self.setToolTip("Aktuelle Seite aktualisieren")
        self.setFlat(True)

        self.setStyleSheet(
            """
            QPushButton {
                border: none;
                background: transparent;
                font-size: 20px;
                padding: 0;
            }

            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.08);
                border-radius: 6px;
            }

            QPushButton:pressed {
                background-color: rgba(255, 255, 255, 0.14);
            }
            """
        )

        self.clicked.connect(
            self.refresh_clicked.emit,
        )