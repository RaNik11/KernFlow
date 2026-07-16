from pathlib import Path

from PySide6.QtWidgets import QApplication


class ThemeManager:

    def __init__(self, app: QApplication):
        self._app = app
        self._theme = "dark"

    def load_dark(self):
        self._load("dark.qss")
        self._theme = "dark"

    def load_light(self):
        self._load("light.qss")
        self._theme = "light"

    def toggle(self):
        if self._theme == "dark":
            self.load_light()
        else:
            self.load_dark()

    def current_theme(self):
        return self._theme

    def _load(self, filename):
        path = (
            Path(__file__)
            .parent
            / "themes"
            / filename
        )

        self._app.setStyleSheet(
            path.read_text(encoding="utf-8")
        )