class DashboardPage(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)

        title = QLabel(
            "NOLE Smart Assistant"
        )

        subtitle = QLabel(
            "Version 0.1"
        )

        layout.addWidget(title)
        layout.addWidget(subtitle)